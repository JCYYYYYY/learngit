"""
数据加载引擎 (数据驱动核心)
- 支持 YAML / JSON / Excel 三种格式
- 自动识别文件类型加载
- 将原始数据解析为 TestCaseData 结构
- 支持变量替换
"""

import os
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from utils.logger import get_logger


# ============================================================
# 数据结构定义
# ============================================================

@dataclass
class RequestSpec:
    """请求规格。"""
    method: str = "GET"
    url: str = ""
    headers: dict = field(default_factory=dict)
    params: dict = field(default_factory=dict)
    json: dict | None = None
    data: dict | None = None
    files: list | None = None


@dataclass
class TestCaseData:
    """单个测试用例数据。"""
    name: str = ""
    description: str = ""
    request: RequestSpec = field(default_factory=RequestSpec)
    assertions: list[dict] = field(default_factory=list)
    extract: list[dict] = field(default_factory=list)
    skip: bool = False
    skip_reason: str = ""
    tags: list[str] = field(default_factory=list)
    setup_vars: dict = field(default_factory=dict)  # 前置变量


@dataclass
class TestSuite:
    """测试套件 (一组测试用例)。"""
    name: str = ""
    description: str = ""
    test_cases: list[TestCaseData] = field(default_factory=list)


# ============================================================
# DataLoader
# ============================================================

class DataLoader:
    """
    数据驱动加载器。

    支持格式:
    - YAML (.yaml / .yml)
    - JSON (.json)
    - Excel (.xlsx)

    用法:
        loader = DataLoader()
        suite = loader.load_file("test_data/yaml/user_api.yaml")
        for tc in suite.test_cases:
            print(tc.name, tc.request.method, tc.request.url)
    """

    def __init__(self):
        self.logger = get_logger()

    # ---- 公共方法 ----

    def load_file(self, file_path: str | Path) -> TestSuite:
        """
        加载单个测试数据文件，自动识别格式。

        Args:
            file_path: 文件路径

        Returns:
            TestSuite 对象
        """
        file_path = Path(file_path)
        ext = file_path.suffix.lower()

        if ext in (".yaml", ".yml"):
            return self.load_yaml(file_path)
        elif ext == ".json":
            return self.load_json(file_path)
        elif ext == ".xlsx":
            return self.load_excel(file_path)
        else:
            raise ValueError(f"不支持的文件格式: {ext} (支持: .yaml, .json, .xlsx)")

    def load_directory(self, dir_path: str | Path) -> list[TestSuite]:
        """
        加载目录下所有测试数据文件。

        Args:
            dir_path: 目录路径

        Returns:
            TestSuite 列表
        """
        suites: list[TestSuite] = []
        dir_path = Path(dir_path)
        if not dir_path.is_dir():
            self.logger.warning(f"目录不存在或不是目录: {dir_path}")
            return suites

        for f in sorted(dir_path.iterdir()):
            if f.suffix.lower() in (".yaml", ".yml", ".json", ".xlsx"):
                try:
                    suite = self.load_file(f)
                    suites.append(suite)
                    self.logger.info(
                        f"Loaded {f.name}: {len(suite.test_cases)} test cases"
                    )
                except Exception as e:
                    self.logger.error(f"Failed to load {f.name}: {e}")

        return suites

    # ---- 格式解析器 ----

    def load_yaml(self, file_path: str | Path) -> TestSuite:
        """从 YAML 文件加载测试用例。"""
        with open(file_path, "r", encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}

        return self._parse_raw(raw, str(file_path))

    def load_json(self, file_path: str | Path) -> TestSuite:
        """从 JSON 文件加载测试用例。"""
        with open(file_path, "r", encoding="utf-8") as f:
            raw = json.load(f)

        return self._parse_raw(raw, str(file_path))

    def load_excel(self, file_path: str | Path, sheet_name: str | None = None) -> TestSuite:
        """
        从 Excel 文件加载测试用例。

        Excel 格式要求:
        - 第一行为表头
        - 表头列: name, description, method, url, headers, params, json_body,
                 data_body, assertions, extract, skip, skip_reason, tags
        - 每行一个测试用例
        """
        try:
            import openpyxl
        except ImportError:
            raise ImportError("load_excel 需要 openpyxl 库: pip install openpyxl")

        wb = openpyxl.load_workbook(file_path)
        ws = wb[sheet_name] if sheet_name else wb.active

        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            return TestSuite(name=os.path.basename(file_path))

        # 第一行为表头
        headers = [str(h).strip().lower() if h else "" for h in rows[0]]
        test_cases: list[TestCaseData] = []

        for row in rows[1:]:
            row_data = dict(zip(headers, row))
            tc = self._excel_row_to_testcase(row_data)
            if tc:
                test_cases.append(tc)

        wb.close()
        return TestSuite(
            name=os.path.basename(file_path),
            description=f"Excel data from {file_path}",
            test_cases=test_cases,
        )

    # ---- 内部方法 ----

    def _parse_raw(self, raw: dict, source: str) -> TestSuite:
        """将原始字典解析为 TestSuite。"""
        suite = TestSuite(
            name=raw.get("test_suite", raw.get("name", "")),
            description=raw.get("description", ""),
        )

        for item in raw.get("test_cases", []):
            tc = self._dict_to_testcase(item)
            suite.test_cases.append(tc)

        return suite

    def _dict_to_testcase(self, item: dict) -> TestCaseData:
        """将字典解析为 TestCaseData。"""
        req_raw = item.get("request", {})

        request = RequestSpec(
            method=req_raw.get("method", "GET"),
            url=req_raw.get("url", ""),
            headers=req_raw.get("headers", {}),
            params=req_raw.get("params", {}),
            json=req_raw.get("json"),
            data=req_raw.get("data"),
            files=req_raw.get("files"),
        )

        return TestCaseData(
            name=item.get("name", ""),
            description=item.get("description", ""),
            request=request,
            assertions=item.get("assertions", []),
            extract=item.get("extract", []),
            skip=item.get("skip", False),
            skip_reason=item.get("skip_reason", ""),
            tags=item.get("tags", []),
            setup_vars=item.get("setup_vars", {}),
        )

    def _excel_row_to_testcase(self, row_data: dict) -> TestCaseData | None:
        """将 Excel 行转换为 TestCaseData。"""
        name = str(row_data.get("name", "")).strip()
        if not name:
            return None  # 跳过空行

        method = str(row_data.get("method", "GET")).strip().upper()
        url = str(row_data.get("url", "")).strip()

        # 解析 JSON 字段
        def _parse_json_field(raw_val: Any) -> Any:
            if raw_val is None or (isinstance(raw_val, str) and raw_val.strip() == ""):
                return None
            if isinstance(raw_val, str):
                try:
                    return json.loads(raw_val)
                except json.JSONDecodeError:
                    return raw_val
            return raw_val

        headers = _parse_json_field(row_data.get("headers")) or {}
        params = _parse_json_field(row_data.get("params")) or {}
        json_body = _parse_json_field(row_data.get("json_body"))
        data_body = _parse_json_field(row_data.get("data_body"))
        assertions = _parse_json_field(row_data.get("assertions")) or []
        extract_rules = _parse_json_field(row_data.get("extract")) or []
        tags_raw = _parse_json_field(row_data.get("tags")) or []
        setup_vars = _parse_json_field(row_data.get("setup_vars")) or {}

        skip = str(row_data.get("skip", "")).strip().lower() in ("true", "yes", "1")
        skip_reason = str(row_data.get("skip_reason", "")).strip()

        return TestCaseData(
            name=name,
            description=str(row_data.get("description", "")).strip(),
            request=RequestSpec(
                method=method,
                url=url,
                headers=headers,
                params=params,
                json=json_body,
                data=data_body,
            ),
            assertions=assertions,
            extract=extract_rules,
            skip=skip,
            skip_reason=skip_reason,
            tags=tags_raw,
            setup_vars=setup_vars,
        )

    @staticmethod
    def all_test_cases(suites: list[TestSuite]) -> list[TestCaseData]:
        """从多个 TestSuite 中提取所有 TestCaseData 的扁平列表。"""
        cases: list[TestCaseData] = []
        for suite in suites:
            cases.extend(suite.test_cases)
        return cases
