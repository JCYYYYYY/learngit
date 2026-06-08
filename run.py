#!/usr/bin/env python
"""
API Automation Test Framework - 统一执行入口

用法:
    python run.py                          # 默认运行 (dev 环境)
    python run.py --env staging            # 指定环境
    python run.py --data test_data/yaml    # 指定数据目录
    python run.py --report allure          # 使用 Allure 报告
    python run.py -n 4                     # 并行执行 (4 workers)
    python run.py -m smoke                 # 仅运行冒烟测试
    python run.py --html                   # 生成自包含 HTML 报告

环境变量:
    API_TEST_ENV        - 等同于 --env
    API_TEST_BASE_URL   - 覆盖 base_url
"""

import argparse
import sys
import time
from pathlib import Path

# 确保项目根目录在 sys.path 中
_PROJECT_ROOT = Path(__file__).resolve().parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))


def main():
    parser = argparse.ArgumentParser(
        description="API Automation Test Framework - 执行入口",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python run.py                          # 默认运行所有用例
  python run.py --env staging            # 指定预发环境
  python run.py -m smoke                 # 仅运行冒烟测试
  python run.py -n 4 --html              # 4 线程并行 + HTML 报告
        """,
    )

    # 环境与数据
    parser.add_argument("--env", default="dev",
                        help="运行环境: dev / staging / prod (默认: dev)")
    parser.add_argument("--data", dest="data_dir", default=None,
                        help="测试数据目录 (默认自动发现)")

    # 用例筛选
    parser.add_argument("-m", "--marker", default=None,
                        help="pytest marker 筛选 (如: smoke, regression)")
    parser.add_argument("-k", "--keyword", default=None,
                        help="用例名称关键字筛选")

    # 报告
    parser.add_argument("--html", action="store_true",
                        help="生成 pytest-html 报告")
    parser.add_argument("--report", choices=["html", "allure", "both"],
                        default="html", help="报告类型 (默认: html)")
    parser.add_argument("--allure-dir", default="reports/allure_results",
                        help="Allure 结果目录")

    # 执行控制
    parser.add_argument("-n", "--parallel", type=int, default=None,
                        help="并行执行的 worker 数量")
    parser.add_argument("--timeout", type=int, default=None,
                        help="单个用例超时时间 (秒)")
    parser.add_argument("--reruns", type=int, default=0,
                        help="失败重跑次数")

    # 其他
    parser.add_argument("--verbose", "-v", action="store_true", default=True,
                        help="详细输出")
    parser.add_argument("pytest_args", nargs="*", default=[],
                        help="透传给 pytest 的其他参数")

    args = parser.parse_args()

    # ---- 构建 pytest 命令 ----
    pytest_args = [
        "test_cases",
        "-v" if args.verbose else "",
        f"--env={args.env}",
    ]

    if args.data_dir:
        pytest_args.append(f"--data-dir={args.data_dir}")

    if args.marker:
        pytest_args.append(f"-m={args.marker}")

    if args.keyword:
        pytest_args.append(f"-k={args.keyword}")

    # 并行执行
    if args.parallel and args.parallel > 1:
        pytest_args.append(f"-n={args.parallel}")

    # 超时
    if args.timeout:
        pytest_args.append(f"--timeout={args.timeout}")

    # 失败重跑
    if args.reruns > 0:
        pytest_args.append(f"--reruns={args.reruns}")

    # 报告
    if args.report in ("html", "both"):
        html_path = str(_PROJECT_ROOT / "reports" / "report.html")
        pytest_args.append(f"--html={html_path}")
        pytest_args.append("--self-contained-html")

    if args.report in ("allure", "both"):
        allure_dir = str(_PROJECT_ROOT / args.allure_dir)
        pytest_args.append(f"--alluredir={allure_dir}")

    # 透传额外参数
    pytest_args.extend(args.pytest_args)

    # 过滤空字符串
    pytest_args = [a for a in pytest_args if a]

    # ---- 打印启动信息 ----
    from core.reporter import Reporter
    Reporter.print_banner("API Automation Test Framework")
    print(f"  Environment: {args.env}")
    print(f"  Report:      {args.report}")
    if args.parallel:
        print(f"  Workers:     {args.parallel}")
    if args.marker:
        print(f"  Marker:      {args.marker}")
    print(f"  Command:     pytest {' '.join(pytest_args)}")

    # ---- 执行 ----
    import pytest

    start_time = time.time()
    exit_code = pytest.main(pytest_args)
    duration = time.time() - start_time

    # ---- 打印结果摘要 ----
    Reporter.print_result(
        exit_code=exit_code,
        passed=0,   # 由 pytest 输出自然展示，此处不再重复统计
        failed=0,
        skipped=0,
        duration=duration,
    )

    sys.exit(exit_code)


if __name__ == "__main__":
    main()
