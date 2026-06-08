"""
断言引擎
- HTTP 状态码断言
- JSONPath 表达式断言
- JSON Schema 校验
- 响应时间断言
- 响应体内容断言
- 响应头断言
"""

import json
from typing import Any

import requests
from jsonpath_ng import parse as jsonpath_parse
from jsonpath_ng.exceptions import JsonPathParserError
from jsonschema import validate as jsonschema_validate
from jsonschema.exceptions import ValidationError as JsonSchemaError

from utils.logger import get_logger


class AssertionError(Exception):
    """断言失败异常。"""
    pass


class AssertionEngine:
    """
    多维度响应断言引擎。

    用法:
        engine = AssertionEngine()
        engine.run(response, [
            {"type": "status_code", "expected": 200},
            {"type": "jsonpath", "expression": "$.code", "expected": 0},
            {"type": "response_time", "max_ms": 3000},
        ])
    """

    SUPPORTED_TYPES = {
        "status_code",
        "jsonpath",
        "json_schema",
        "response_time",
        "contains",
        "headers",
    }

    def __init__(self):
        self.logger = get_logger()
        self._results: list[dict] = []

    def run(
        self,
        response: requests.Response,
        assertions: list[dict],
        elapsed_ms: int = 0,
    ) -> list[dict]:
        """
        批量执行断言规则。

        Args:
            response:   requests.Response 对象
            assertions: 断言规则列表
            elapsed_ms: 请求耗时 (毫秒)，用于 response_time 断言

        Returns:
            断言结果列表 [{"type": ..., "passed": True/False, "message": ...}, ...]

        Raises:
            AssertionError: 当任意断言失败时
        """
        self._results = []
        failures: list[str] = []

        for i, rule in enumerate(assertions):
            rule_type = rule.get("type", "")
            rule_desc = rule.get("description", f"assertion #{i+1}")

            if rule_type not in self.SUPPORTED_TYPES:
                self.logger.warning(f"  ⚠ 未知断言类型: {rule_type}")
                continue

            try:
                handler = getattr(self, f"_assert_{rule_type}")
                handler(response, rule, elapsed_ms)
                self._results.append({
                    "index": i,
                    "type": rule_type,
                    "passed": True,
                    "message": f"[PASS] {rule_desc}",
                })
                self.logger.info(f"  ✓ {rule_desc}")
            except AssertionError as e:
                self._results.append({
                    "index": i,
                    "type": rule_type,
                    "passed": False,
                    "message": str(e),
                })
                failures.append(str(e))
                self.logger.error(f"  ✗ {rule_desc}: {e}")

        if failures:
            raise AssertionError(
                f"{len(failures)}/{len(assertions)} assertions failed:\n  "
                + "\n  ".join(failures)
            )

        return self._results

    # ---- 各断言实现 ----

    def _assert_status_code(
        self, response: requests.Response, rule: dict, elapsed_ms: int = 0
    ) -> None:
        expected = rule.get("expected")
        actual = response.status_code
        if actual != expected:
            raise AssertionError(
                f"status_code: expected={expected}, actual={actual}"
            )

    def _assert_jsonpath(
        self, response: requests.Response, rule: dict, elapsed_ms: int = 0
    ) -> None:
        expression = rule.get("expression", "$")
        expected = rule.get("expected")
        operator = rule.get("operator", "eq")
        exists_check = rule.get("exists")

        try:
            body = response.json()
        except Exception:
            raise AssertionError(f"jsonpath: response is not valid JSON: {response.text[:200]}")

        try:
            jsonpath_expr = jsonpath_parse(expression)
            matches = jsonpath_expr.find(body)
        except JsonPathParserError as e:
            raise AssertionError(f"jsonpath: invalid expression '{expression}': {e}")

        # 检查是否存在
        if exists_check is not None:
            if exists_check and not matches:
                raise AssertionError(f"jsonpath: '{expression}' does not exist in response")
            if not exists_check and matches:
                raise AssertionError(f"jsonpath: '{expression}' unexpectedly exists in response")
            return

        # 取匹配值
        if not matches:
            raise AssertionError(f"jsonpath: '{expression}' not found in response")

        actual = matches[0].value if len(matches) == 1 else [m.value for m in matches]

        # 比较
        if not self._compare(actual, expected, operator):
            raise AssertionError(
                f"jsonpath: '{expression}' expected {operator} '{expected}', but got '{actual}'"
            )

    def _assert_json_schema(
        self, response: requests.Response, rule: dict, elapsed_ms: int = 0
    ) -> None:
        schema = rule.get("schema", {})
        try:
            body = response.json()
            jsonschema_validate(instance=body, schema=schema)
        except json.JSONDecodeError:
            raise AssertionError("json_schema: response is not valid JSON")
        except JsonSchemaError as e:
            raise AssertionError(f"json_schema: {e.message}")

    def _assert_response_time(
        self, response: requests.Response, rule: dict, elapsed_ms: int = 0
    ) -> None:
        max_ms = rule.get("max_ms", 5000)
        if elapsed_ms > max_ms:
            raise AssertionError(
                f"response_time: {elapsed_ms}ms exceeds max {max_ms}ms"
            )

    def _assert_contains(
        self, response: requests.Response, rule: dict, elapsed_ms: int = 0
    ) -> None:
        text = rule.get("text", "")
        if text not in response.text:
            raise AssertionError(
                f"contains: '{text[:100]}' not found in response body"
            )

    def _assert_headers(
        self, response: requests.Response, rule: dict, elapsed_ms: int = 0
    ) -> None:
        expected_headers = rule.get("expected", {})
        for key, expected_value in expected_headers.items():
            actual_value = response.headers.get(key)
            if actual_value != expected_value:
                raise AssertionError(
                    f"header '{key}': expected='{expected_value}', actual='{actual_value}'"
                )

    # ---- 辅助 ----

    @staticmethod
    def _compare(actual: Any, expected: Any, operator: str) -> bool:
        """比较两个值。"""
        operators = {
            "eq": lambda a, e: a == e,
            "neq": lambda a, e: a != e,
            "gt": lambda a, e: a > e,
            "gte": lambda a, e: a >= e,
            "lt": lambda a, e: a < e,
            "lte": lambda a, e: a <= e,
            "contains": lambda a, e: e in str(a),
            "in": lambda a, e: a in e,
        }
        op_func = operators.get(operator, operators["eq"])
        return op_func(actual, expected)

    @property
    def results(self) -> list[dict]:
        """获取最近一次 run() 的结果。"""
        return self._results.copy()
