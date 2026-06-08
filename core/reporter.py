"""
测试报告生成器
- HTML 报告 (基于 pytest-html)
- Allure 报告支持
- 测试结果统计摘要
"""

import os
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from utils.logger import get_logger


class Reporter:
    """
    测试报告生成器。

    用法:
        reporter = Reporter()
        reporter.generate_summary(pytest_exit_code, results_dir="reports")
    """

    def __init__(self, report_dir: str = "reports"):
        self.report_dir = Path(report_dir)
        self.logger = get_logger()
        os.makedirs(self.report_dir, exist_ok=True)

    def generate_summary(
        self,
        exit_code: int,
        duration: float = 0,
        total: int = 0,
        passed: int = 0,
        failed: int = 0,
        skipped: int = 0,
    ) -> str:
        """
        生成 JSON 格式的测试摘要。

        Args:
            exit_code: pytest 退出码
            duration: 总耗时 (秒)
            total: 总用例数
            passed: 通过数
            failed: 失败数
            skipped: 跳过数

        Returns:
            摘要文件路径
        """
        summary = {
            "timestamp": datetime.now().isoformat(),
            "duration_seconds": round(duration, 2),
            "exit_code": exit_code,
            "result": "PASSED" if exit_code == 0 else "FAILED",
            "totals": {
                "total": total,
                "passed": passed,
                "failed": failed,
                "skipped": skipped,
            },
            "pass_rate": f"{round(passed / total * 100, 1)}%" if total > 0 else "N/A",
        }

        file_path = self.report_dir / "summary.json"
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)

        self.logger.info(f"Test summary written to {file_path}")
        return str(file_path)

    def get_html_report_path(self) -> str:
        """获取 HTML 报告路径。"""
        return str(self.report_dir / "report.html")

    def get_allure_results_dir(self) -> str:
        """获取 Allure 结果目录。"""
        allure_dir = self.report_dir / "allure_results"
        os.makedirs(allure_dir, exist_ok=True)
        return str(allure_dir)

    @staticmethod
    def print_banner(text: str) -> None:
        """打印横幅标题。"""
        width = 60
        print("\n" + "=" * width)
        print(f"  {text}")
        print("=" * width)

    @staticmethod
    def print_result(exit_code: int, passed: int, failed: int, skipped: int,
                     duration: float) -> None:
        """打印测试结果到控制台。"""
        total = passed + failed + skipped
        status = "✅ ALL PASSED" if exit_code == 0 else "❌ FAILED"

        print("\n" + "─" * 50)
        print(f"  Result:    {status}")
        print(f"  Duration:  {duration:.2f}s")
        print(f"  Total:     {total}")
        print(f"  Passed:    {passed}")
        print(f"  Failed:    {failed}")
        print(f"  Skipped:   {skipped}")
        if total > 0:
            print(f"  Pass Rate: {passed/total*100:.1f}%")
        print("─" * 50 + "\n")
