"""
Python 风格 API 测试用例示例
- 演示如何使用框架的核心组件编写测试
- 适用于复杂逻辑 / 无法用 YAML 描述的场景
"""

import pytest

from core.assertion_engine import AssertionEngine
from core.http_client import HTTPClient
from core.context import RuntimeContext


class TestUserAPI:
    """用户管理 API 测试 (Python 代码风格)。"""

    @pytest.fixture(autouse=True)
    def setup(self, http_client: HTTPClient, context: RuntimeContext):
        """每个用例的前置设置。"""
        self.client = http_client
        self.context = context
        self.assertion = AssertionEngine()

    # ---- 基础用例 ----

    def test_get_users_returns_200(self):
        """获取用户列表 - 应返回 200。"""
        resp = self.client.get("/api/users")

        self.assertion.run(resp, [
            {"type": "status_code", "expected": 200},
            {"type": "response_time", "max_ms": 5000},
        ])

    def test_get_users_returns_list(self):
        """获取用户列表 - 应返回数组。"""
        resp = self.client.get("/api/users")

        self.assertion.run(resp, [
            {"type": "status_code", "expected": 200},
        ])

        data = resp.json()
        assert isinstance(data, list), f"预期返回列表，实际: {type(data)}"

    # ---- 数据创建与验证 ----

    def test_create_and_verify_user(self):
        """创建用户并验证返回数据。"""
        new_user = {
            "username": "test_user_001",
            "email": "test@example.com",
            "role": "member",
        }

        resp = self.client.post("/api/users", json=new_user)

        self.assertion.run(resp, [
            {"type": "status_code", "expected": 201},
            {"type": "jsonpath", "expression": "$.username", "expected": "test_user_001"},
            {"type": "jsonpath", "expression": "$.email", "expected": "test@example.com"},
        ])

    # ---- 错误处理 ----

    def test_get_nonexistent_user_returns_404(self):
        """获取不存在的用户 - 应返回 404。"""
        resp = self.client.get("/api/users/999999")

        self.assertion.run(resp, [
            {"type": "status_code", "expected": 404},
        ])

    def test_create_user_missing_required_field(self):
        """创建用户缺少必填字段 - 应返回 400。"""
        resp = self.client.post("/api/users", json={"email": "no_username@test.com"})

        self.assertion.run(resp, [
            {"type": "status_code", "expected": 400},
            {"type": "jsonpath", "expression": "$.code", "expected": 400},
        ])

    # ---- 请求链 ----

    def test_login_then_access_profile(self):
        """登录后使用 token 访问个人信息 - 演示请求链。"""
        # Step 1: 登录
        login_resp = self.client.post("/api/login", json={
            "username": "admin",
            "password": "123456",
        })

        self.assertion.run(login_resp, [
            {"type": "status_code", "expected": 200},
        ])

        # 提取 token
        self.context.extract(login_resp, [
            {"name": "token", "source": "jsonpath", "expression": "$.data.token"},
        ])

        token = self.context.get("token")
        if not token:
            pytest.skip("无法获取登录 token，跳过后续测试")

        # Step 2: 使用 token 访问个人信息
        self.client.set_auth_token(token)
        profile_resp = self.client.get("/api/user/profile")

        self.assertion.run(profile_resp, [
            {"type": "status_code", "expected": 200},
            {"type": "jsonpath", "expression": "$.username", "exists": True},
        ])


class TestHealthCheck:
    """健康检查 / 基础可用性测试。"""

    def test_health_endpoint(self, http_client: HTTPClient):
        """健康检查接口 - 应返回正常状态。"""
        engine = AssertionEngine()
        resp = http_client.get("/api/health")

        engine.run(resp, [
            {"type": "status_code", "expected": 200},
            {"type": "response_time", "max_ms": 3000},
        ])
