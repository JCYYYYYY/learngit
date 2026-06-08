"""
数据驱动测试用例入口
- 读取 YAML/JSON/Excel 测试数据
- 自动生成 pytest 参数化用例
- 执行请求 → 提取变量 → 断言
"""

import os
import time
from pathlib import Path

import pytest

from core.data_loader import DataLoader, TestCaseData
from core.assertion_engine import AssertionEngine
from core.context import RuntimeContext
from core.http_client import HTTPClient


# ============================================================
# 数据加载
# ============================================================

def _discover_data_dirs(request) -> list[str]:
    """发现测试数据目录。"""
    data_dir_opt = request.config.getoption("--data-dir", default=None)
    if data_dir_opt:
        return [data_dir_opt]

    # 从 config 获取
    from core.config_manager import ConfigManager
    env = request.config.getoption("--env", default="dev")
    cfg = ConfigManager(env=env)
    dirs = cfg.get("data_driven.data_dirs", [])
    if dirs:
        return dirs

    # 默认目录
    return ["test_data/yaml", "test_data/json"]


def load_all_test_cases(request) -> list[TestCaseData]:
    """加载所有测试数据目录中的用例。"""
    loader = DataLoader()
    data_dirs = _discover_data_dirs(request)
    all_cases: list[TestCaseData] = []

    for dir_path in data_dirs:
        # 支持相对于项目根目录的路径
        if not os.path.isabs(dir_path):
            dir_path = str(Path(__file__).resolve().parent.parent / dir_path)
        if os.path.isdir(dir_path):
            suites = loader.load_directory(dir_path)
            for suite in suites:
                all_cases.extend(suite.test_cases)

    return all_cases


# ============================================================
# 测试用例生成
# ============================================================

def _parametrize_id(tc: TestCaseData) -> str:
    """生成参数化用例 ID。"""
    return tc.name.replace(" ", "_")


def pytest_generate_tests(metafunc):
    """
    pytest 钩子: 动态生成数据驱动测试用例。

    检测到 test_data_driven 参数时，自动加载测试数据并参数化。
    """
    if "test_data" in metafunc.fixturenames:
        try:
            cases = load_all_test_cases(metafunc)
            if cases:
                metafunc.parametrize(
                    "test_data",
                    cases,
                    ids=_parametrize_id,
                    indirect=False,
                )
        except Exception:
            pass  # 加载失败时静默，让空集合处理


# ============================================================
# 测试执行
# ============================================================

@pytest.mark.data_driven
class TestDataDriven:
    """数据驱动测试集。"""

    def test_data_driven(
        self,
        test_data: TestCaseData,
        http_client: HTTPClient,
        context: RuntimeContext,
        request,
    ):
        """
        通用数据驱动测试执行器。

        流程:
        1. 跳过标记
        2. 设置前置变量
        3. 变量替换 (URL、Headers、Body、Params)
        4. 发送 HTTP 请求
        5. 提取响应数据到上下文
        6. 执行断言
        """
        # --- 跳过控制 ---
        if test_data.skip:
            pytest.skip(reason=test_data.skip_reason or "标记为跳过")

        # --- 前置变量 ---
        if test_data.setup_vars:
            context.set_bulk(test_data.setup_vars)

        # --- 变量替换 ---
        req_spec = test_data.request
        url = context.substitute(req_spec.url)
        headers = context.substitute_dict(req_spec.headers)
        params = context.substitute_dict(req_spec.params)
        json_body = context.substitute_dict(req_spec.json) if req_spec.json else None
        data_body = context.substitute_dict(req_spec.data) if req_spec.data else None

        # --- 发送请求 ---
        start_time = time.time()

        response = http_client.request(
            method=req_spec.method,
            url=url,
            params=params,
            json=json_body,
            data=data_body,
            headers=headers,
            files=req_spec.files,
        )

        elapsed_ms = round((time.time() - start_time) * 1000)

        # --- 提取变量 ---
        if test_data.extract:
            context.extract(response, test_data.extract)

        # --- 断言 ---
        if test_data.assertions:
            engine = AssertionEngine()
            try:
                engine.run(response, test_data.assertions, elapsed_ms)
            except AssertionError as e:
                pytest.fail(str(e))

    # ---- 标记过滤 ----

    @pytest.mark.smoke
    def test_data_driven_smoke(
        self,
        test_data: TestCaseData,
        http_client: HTTPClient,
        context: RuntimeContext,
        request,
    ):
        """冒烟测试 - 仅运行带有 smoke 标签的用例。"""
        if "smoke" not in test_data.tags:
            pytest.skip("非冒烟测试用例")
        # 委托给通用方法
        self.test_data_driven(test_data, http_client, context, request)
