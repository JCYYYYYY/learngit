"""
运行时上下文管理器
- 存储提取的响应数据 (如 token, user_id)
- 支持 $variable 变量替换
- 支持从 HTTP 响应中按规则提取数据
"""

import re
from typing import Any

from jsonpath_ng import parse as jsonpath_parse
from jsonpath_ng.exceptions import JsonPathParserError


class RuntimeContext:
    """
    运行时变量上下文。

    用于跨请求传递数据:
    1. 从响应中提取数据 → set()
    2. 在后续请求中引用 → substitute()
    3. 支持 $var_name 语法

    用法:
        ctx = RuntimeContext()
        ctx.set("token", "abc123")
        url = ctx.substitute("/api/user?id=$token")  # → "/api/user?id=abc123"
    """

    def __init__(self):
        self._variables: dict[str, Any] = {}

    def set(self, key: str, value: Any) -> None:
        """存储一个变量。"""
        self._variables[key] = value

    def get(self, key: str, default: Any = None) -> Any:
        """获取变量值。"""
        return self._variables.get(key, default)

    def set_bulk(self, mapping: dict[str, Any]) -> None:
        """批量存储变量。"""
        self._variables.update(mapping)

    def substitute(self, text: str) -> str:
        """
        替换文本中的 $variable 变量为实际值。

        支持:
        - $var_name → 简单替换
        - ${var_name} → 花括号语法 (兼容未来扩展)
        - $$ → 转义为单个 $

        Args:
            text: 包含变量引用的文本

        Returns:
            替换后的文本
        """
        if not isinstance(text, str):
            return text

        def replacer(match: re.Match) -> str:
            var_name = match.group(1) or match.group(2)
            value = self._variables.get(var_name)
            if value is None:
                # 保留原样，不替换未定义的变量
                return match.group(0)
            return str(value)

        # 匹配 $var_name 或 ${var_name}，但不匹配 $$
        pattern = r'\$(?:{([a-zA-Z_][a-zA-Z0-9_]*)}|([a-zA-Z_][a-zA-Z0-9_]*))'
        result = re.sub(pattern, replacer, text)
        # 将 $$ 还原为 $
        result = result.replace("$$", "$")
        return result

    def substitute_dict(self, data: dict | list | Any) -> Any:
        """
        递归替换字典/列表中的变量。

        Args:
            data: 包含变量的数据结构

        Returns:
            替换后的数据结构
        """
        if isinstance(data, dict):
            return {k: self.substitute_dict(v) for k, v in data.items()}
        elif isinstance(data, list):
            return [self.substitute_dict(item) for item in data]
        elif isinstance(data, str):
            return self.substitute(data)
        else:
            return data

    def extract(self, response: Any, rules: list[dict]) -> None:
        """
        从 HTTP 响应中按规则提取数据并存入上下文。

        每条规则格式:
            - name: 变量名
              source: "jsonpath" | "header" | "status_code" | "body"
              expression: JSONPath 表达式 (source=jsonpath 时)
              default: 默认值 (可选)

        Args:
            response: requests.Response 对象
            rules: 提取规则列表
        """
        import json as _json

        for rule in rules:
            name = rule.get("name")
            source = rule.get("source", "jsonpath")
            expression = rule.get("expression", "")
            default = rule.get("default")

            if not name:
                continue

            try:
                if source == "status_code":
                    self.set(name, response.status_code)

                elif source == "header":
                    value = response.headers.get(expression, default)
                    self.set(name, value)

                elif source == "body":
                    self.set(name, response.text)

                elif source == "jsonpath":
                    try:
                        body = response.json()
                    except Exception:
                        body = {}
                    try:
                        jsonpath_expr = jsonpath_parse(expression)
                        matches = jsonpath_expr.find(body)
                        if matches:
                            # 单个匹配 → 取标量值；多个匹配 → 取列表
                            if len(matches) == 1:
                                self.set(name, matches[0].value)
                            else:
                                self.set(name, [m.value for m in matches])
                        else:
                            if default is not None:
                                self.set(name, default)
                    except JsonPathParserError:
                        if default is not None:
                            self.set(name, default)

            except Exception:
                if default is not None:
                    self.set(name, default)

    def clear(self) -> None:
        """清空所有变量。"""
        self._variables.clear()

    def as_dict(self) -> dict[str, Any]:
        """返回当前变量的副本。"""
        return self._variables.copy()

    def __contains__(self, key: str) -> bool:
        return key in self._variables

    def __repr__(self) -> str:
        keys = list(self._variables.keys())
        return f"<RuntimeContext vars={keys}>"
