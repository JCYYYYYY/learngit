"""
pytest 全局 fixtures
- config: session 级别，配置管理
- http_client: session 级别，HTTP 客户端
- context: function 级别，运行时上下文 (每个测试用例独立)
"""

import pytest

from core.config_manager import ConfigManager
from core.http_client import HTTPClient
from core.context import RuntimeContext
from utils.logger import setup_logger


def pytest_addoption(parser):
    """注册自定义命令行参数。"""
    parser.addoption(
        "--env",
        action="store",
        default="dev",
        help="运行环境: dev / staging / prod",
    )
    parser.addoption(
        "--data-dir",
        action="store",
        default=None,
        help="测试数据目录 (默认加载 config/settings.yaml 中配置的目录)",
    )


@pytest.fixture(scope="session")
def env(request) -> str:
    return request.config.getoption("--env", default="dev")


@pytest.fixture(scope="session")
def config(env: str) -> ConfigManager:
    """Session 级别: 配置管理器。"""
    setup_logger()
    return ConfigManager(env=env)


@pytest.fixture(scope="session")
def http_client(config: ConfigManager) -> HTTPClient:
    """Session 级别: HTTP 客户端 (复用连接池)。"""
    client = HTTPClient(config)
    yield client
    client.close()


@pytest.fixture(scope="function")
def context() -> RuntimeContext:
    """Function 级别: 每个测试用例独立的上下文。"""
    ctx = RuntimeContext()
    yield ctx
    ctx.clear()
