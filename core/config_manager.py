"""
配置管理器
- 加载 settings.yaml + 环境配置合并
- 支持点号分隔的嵌套 key 取值
- 环境变量覆盖支持
"""

import os
from pathlib import Path
from typing import Any

import yaml

from utils.helpers import deep_merge, resolve_nested_key


class ConfigManager:
    """
    多环境配置管理器。

    加载顺序 (后加载的覆盖前面的):
    1. config/settings.yaml (全局默认)
    2. config/env/{env}.yaml (环境特定)
    3. 环境变量 (以 API_TEST_ 开头)

    用法:
        config = ConfigManager(env="staging")
        base_url = config.base_url
        timeout = config.get("timeout")
    """

    def __init__(self, env: str = "dev", config_dir: str | None = None):
        """
        Args:
            env: 环境名称 (dev / staging / prod)
            config_dir: 配置文件目录，默认使用相对于此文件的 ../config
        """
        self.env = env

        if config_dir is None:
            config_dir = Path(__file__).resolve().parent.parent / "config"
        self.config_dir = Path(config_dir)

        self._data: dict[str, Any] = {}
        self._load()

    def _load(self) -> None:
        """加载并合并所有配置源。"""
        # 1. 加载全局 settings.yaml
        settings_path = self.config_dir / "settings.yaml"
        if settings_path.exists():
            with open(settings_path, "r", encoding="utf-8") as f:
                raw = yaml.safe_load(f) or {}
            self._data = raw.get("default", {}).copy()

        # 2. 加载环境配置覆盖
        env_path = self.config_dir / "env" / f"{self.env}.yaml"
        if env_path.exists():
            with open(env_path, "r", encoding="utf-8") as f:
                env_config = yaml.safe_load(f) or {}
            self._data = deep_merge(self._data, env_config)

        # 3. 环境变量覆盖 (API_TEST_BASE_URL -> base_url)
        for key, value in os.environ.items():
            if key.startswith("API_TEST_"):
                config_key = key[len("API_TEST_"):].lower()
                # 尝试转换类型
                if value.lower() in ("true", "false"):
                    value = value.lower() == "true"
                elif value.isdigit():
                    value = int(value)
                self._data[config_key] = value

    def get(self, key: str, default: Any = None) -> Any:
        """
        通过点号分隔的 key 获取配置值。

        Args:
            key: 配置键，支持 "parent.child" 嵌套访问
            default: 默认值

        Returns:
            配置值
        """
        return resolve_nested_key(self._data, key, default)

    @property
    def base_url(self) -> str:
        return self.get("base_url", "")

    @property
    def timeout(self) -> int:
        return self.get("timeout", 30)

    @property
    def retry(self) -> int:
        return self.get("retry", 0)

    @property
    def retry_interval(self) -> int:
        return self.get("retry_interval", 1)

    @property
    def verify_ssl(self) -> bool:
        return self.get("verify_ssl", True)

    @property
    def headers(self) -> dict:
        return self.get("headers", {})

    def __repr__(self) -> str:
        return f"<ConfigManager env={self.env}>"
