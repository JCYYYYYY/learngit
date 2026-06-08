"""
通用辅助函数
"""

from typing import Any


def deep_merge(base: dict, override: dict) -> dict:
    """
    深度合并两个字典。

    Args:
        base:   基础字典
        override: 覆盖字典 (优先级更高)

    Returns:
        合并后的新字典
    """
    result = base.copy()
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def resolve_nested_key(data: dict, key: str, default: Any = None) -> Any:
    """
    通过点号分隔的 key 路径从嵌套字典中取值。

    Args:
        data: 源字典
        key:  点号分隔的路径 (如 "parent.child.grandchild")
        default: 未找到时的默认值

    Returns:
        取到的值，或 default
    """
    keys = key.split(".")
    current: Any = data
    for k in keys:
        if isinstance(current, dict):
            current = current.get(k)
            if current is None:
                return default
        else:
            return default
    return current
