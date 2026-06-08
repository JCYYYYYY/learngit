# API Automation Test Framework

一个基于 **Python + pytest + requests** 的数据驱动 API 自动化测试框架。

## 特性

- 📊 **数据驱动**: 支持 YAML / JSON / Excel 三种测试数据格式，测试逻辑与数据分离
- 🌍 **多环境**: dev / staging / prod 环境配置一键切换，支持环境变量覆盖
- 🔗 **请求链**: 内置运行时上下文，支持响应数据提取与跨请求变量传递
- ✅ **丰富断言**: 状态码 / JSONPath / JSON Schema / 响应时间 / 响应头 / 内容包含
- 📝 **日志系统**: 请求/响应自动记录，双输出 (控制台 + 文件)，彩色日志
- 📈 **测试报告**: 支持 pytest-html 和 Allure 两种报告
- 🚀 **并行执行**: 基于 pytest-xdist 的多线程并行
- 🔧 **可扩展**: 同时支持 YAML 声明式和 Python 代码式两种用例编写方式

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置环境

编辑 `config/env/dev.yaml` 设置你的 API 地址:

```yaml
base_url: "http://localhost:8080"
```

### 3. 编写测试数据 (YAML)

在 `test_data/yaml/` 目录下创建 `.yaml` 文件:

```yaml
test_suite: "示例 API"
test_cases:
  - name: "获取用户列表"
    tags: ["smoke"]
    request:
      method: GET
      url: "/api/users"
    assertions:
      - type: status_code
        expected: 200
      - type: response_time
        max_ms: 5000

  - name: "用户登录"
    request:
      method: POST
      url: "/api/login"
      json:
        username: "admin"
        password: "123456"
    assertions:
      - type: status_code
        expected: 200
      - type: jsonpath
        expression: "$.data.token"
        exists: true
    extract:
      - name: "auth_token"
        source: "jsonpath"
        expression: "$.data.token"

  - name: "获取个人信息 (使用登录 token)"
    request:
      method: GET
      url: "/api/user/profile"
      headers:
        Authorization: "Bearer $auth_token"
    assertions:
      - type: status_code
        expected: 200
```

### 4. 运行测试

```bash
# 运行全部用例 (dev 环境)
python run.py

# 指定环境
python run.py --env staging

# 仅运行冒烟测试
python run.py -m smoke

# 并行执行 + HTML 报告
python run.py -n 4 --html

# 使用 Allure 报告
python run.py --report allure
```

## 项目结构

```
api_test_framework/
├── config/                     # 配置层
│   ├── settings.yaml           #   全局默认配置
│   └── env/                    #   环境配置 (dev/staging/prod)
├── test_data/                  # 测试数据
│   ├── yaml/                   #   YAML 格式
│   ├── json/                   #   JSON 格式
│   └── excel/                  #   Excel 格式
├── test_cases/                 # 测试用例
│   ├── conftest.py             #   pytest fixtures
│   ├── test_data_driven.py     #   数据驱动入口
│   └── test_user_api.py        #   Python 风格示例
├── core/                       # 框架核心
│   ├── config_manager.py       #   配置管理
│   ├── context.py              #   运行时上下文
│   ├── http_client.py          #   HTTP 客户端
│   ├── assertion_engine.py     #   断言引擎
│   ├── data_loader.py          #   数据加载器
│   └── reporter.py             #   报告生成
├── utils/                      # 工具
│   ├── logger.py               #   日志
│   └── helpers.py              #   辅助函数
├── reports/                    # 报告输出
├── logs/                       # 日志输出
├── pytest.ini                  # pytest 配置
├── requirements.txt            # 依赖
└── run.py                      # 执行入口
```

## 支持的断言类型

| 类型 | 说明 | 配置 |
|------|------|------|
| `status_code` | HTTP 状态码 | `expected: 200` |
| `jsonpath` | JSON 路径匹配 | `expression: "$.data.id"`, `expected: 1`, `operator: eq` |
| `json_schema` | JSON Schema 校验 | `schema: {type: object, ...}` |
| `response_time` | 响应时间 (ms) | `max_ms: 3000` |
| `contains` | 响应体包含文本 | `text: "success"` |
| `headers` | 响应头校验 | `expected: {"Content-Type": "application/json"}` |

## 变量提取与引用

在 YAML 中通过 `extract` 从响应中提取数据，后续用例通过 `$变量名` 引用：

```yaml
extract:
  - name: "token"          # 变量名
    source: "jsonpath"      # 提取方式
    expression: "$.data.token"  # JSONPath 表达式
```

支持的提取源: `jsonpath` / `header` / `status_code` / `body`

## Python 代码风格用例

复杂逻辑场景可以用 Python 编写：

```python
def test_login_flow(http_client, context):
    # 登录
    resp = http_client.post("/api/login", json={"username": "admin", "password": "123"})
    engine = AssertionEngine()
    engine.run(resp, [{"type": "status_code", "expected": 200}])

    # 提取 token
    context.extract(resp, [
        {"name": "token", "source": "jsonpath", "expression": "$.data.token"}
    ])

    # 使用 token 请求
    http_client.set_auth_token(context.get("token"))
    profile = http_client.get("/api/user/profile")
    engine.run(profile, [{"type": "status_code", "expected": 200}])
```

## 命令行参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--env` | 运行环境 | `dev` |
| `--data` | 测试数据目录 | 自动发现 |
| `-m` | pytest marker 筛选 | 全部 |
| `-k` | 用例名称关键字 | 全部 |
| `--html` | 生成 HTML 报告 | 否 |
| `--report` | 报告类型 (html/allure/both) | `html` |
| `-n` | 并行 worker 数 | 1 |
| `--reruns` | 失败重跑次数 | 0 |
