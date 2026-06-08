"""
HTTP 客户端封装
- 基于 requests.Session 复用连接
- 可配置的超时与重试
- 自动日志记录 (请求/响应详情及耗时)
- 支持 SSL 验证开关
"""

import time
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from utils.logger import get_logger


class HTTPClient:
    """
    统一 HTTP 请求客户端。

    用法:
        config = ConfigManager(env="dev")
        client = HTTPClient(config)
        resp = client.get("/api/users")
        resp = client.post("/api/login", json={"user": "admin"})
    """

    def __init__(self, config: Any):
        """
        Args:
            config: ConfigManager 实例
        """
        self.config = config
        self.logger = get_logger()

        self._session = requests.Session()
        self._setup_session()

    def _setup_session(self) -> None:
        """配置 session: 重试策略、默认 headers。"""
        # 重试策略
        retry_count = self.config.retry
        if retry_count > 0:
            retry_strategy = Retry(
                total=retry_count,
                backoff_factor=self.config.retry_interval,
                status_forcelist=[429, 500, 502, 503, 504],
                allowed_methods=["GET", "HEAD", "OPTIONS"],
            )
            adapter = HTTPAdapter(max_retries=retry_strategy)
            self._session.mount("http://", adapter)
            self._session.mount("https://", adapter)

        # 默认请求头
        default_headers = self.config.headers.copy()
        if default_headers:
            self._session.headers.update(default_headers)

        # SSL 验证
        self._session.verify = self.config.verify_ssl

    def _build_url(self, path: str) -> str:
        """拼接完整 URL。"""
        if path.startswith(("http://", "https://")):
            return path
        base = self.config.base_url.rstrip("/")
        path = path.lstrip("/")
        return f"{base}/{path}"

    def request(
        self,
        method: str,
        url: str,
        params: dict | None = None,
        data: dict | None = None,
        json: dict | None = None,
        headers: dict | None = None,
        files: list | None = None,
        timeout: int | None = None,
        **kwargs: Any,
    ) -> requests.Response:
        """
        统一请求入口。

        Args:
            method:  HTTP 方法 (GET/POST/PUT/DELETE/PATCH)
            url:    请求路径或完整 URL
            params: query 参数
            data:   form/data 请求体
            json:   JSON 请求体
            headers: 额外请求头 (会与默认头合并)
            files:  上传文件列表 [("field_name", ("filename", open(...), "mime/type")), ...]
            timeout: 超时时间 (秒)，默认使用配置值
            **kwargs: 其他 requests 参数

        Returns:
            requests.Response 对象
        """
        full_url = self._build_url(url)
        timeout = timeout or self.config.timeout

        # 合并请求头
        merged_headers = {}
        if headers:
            merged_headers.update(headers)

        # 日志 - 请求
        self.logger.info(f"→ {method.upper()} {full_url}")
        self.logger.debug(f"  Request Headers: {merged_headers}")
        if params:
            self.logger.debug(f"  Request Params:  {params}")
        if json:
            self.logger.debug(f"  Request JSON:    {json}")
        if data:
            self.logger.debug(f"  Request Data:    {data}")

        start_time = time.time()

        # 处理文件上传
        req_files = None
        if files:
            req_files = []
            for f in files:
                if isinstance(f, dict):
                    for field, file_spec in f.items():
                        req_files.append(
                            (field, (file_spec["filename"],
                                     open(file_spec["path"], "rb"),
                                     file_spec.get("mime_type", "application/octet-stream")))
                        )
                elif isinstance(f, (tuple, list)) and len(f) >= 2:
                    req_files.append(tuple(f))

        try:
            response = self._session.request(
                method=method.upper(),
                url=full_url,
                params=params,
                data=data,
                json=json,
                headers=merged_headers,
                files=req_files,
                timeout=timeout,
                **kwargs,
            )
        finally:
            # 关闭已打开的文件句柄
            if req_files:
                for _, file_tuple in req_files:
                    if len(file_tuple) >= 3 and hasattr(file_tuple[2], 'close'):
                        pass  # 文件句柄由 requests 管理

        elapsed_ms = round((time.time() - start_time) * 1000)

        # 日志 - 响应
        self._log_response(response, elapsed_ms)

        return response

    def _log_response(self, response: requests.Response, elapsed_ms: int) -> None:
        """记录响应详情。"""
        status = response.status_code
        log_level = "info" if 200 <= status < 400 else "warning" if status < 500 else "error"

        log_func = getattr(self.logger, log_level)
        log_func(f"← {status} [{elapsed_ms}ms] {response.request.method} {response.request.url}")

        # DEBUG 级别记录响应体 (截断过长内容)
        try:
            body = response.text
            if len(body) > 2000:
                body = body[:2000] + "...[truncated]"
            self.logger.debug(f"  Response Body: {body}")
        except Exception:
            pass

    # ---- 快捷方法 ----

    def get(self, url: str, params: dict | None = None, **kwargs: Any) -> requests.Response:
        return self.request("GET", url, params=params, **kwargs)

    def post(self, url: str, json: dict | None = None, data: dict | None = None,
             **kwargs: Any) -> requests.Response:
        return self.request("POST", url, json=json, data=data, **kwargs)

    def put(self, url: str, json: dict | None = None, data: dict | None = None,
            **kwargs: Any) -> requests.Response:
        return self.request("PUT", url, json=json, data=data, **kwargs)

    def delete(self, url: str, **kwargs: Any) -> requests.Response:
        return self.request("DELETE", url, **kwargs)

    def patch(self, url: str, json: dict | None = None, **kwargs: Any) -> requests.Response:
        return self.request("PATCH", url, json=json, **kwargs)

    # ---- 辅助方法 ----

    def set_header(self, key: str, value: str) -> None:
        """动态设置全局请求头 (影响后续所有请求)。"""
        self._session.headers[key] = value

    def set_auth_token(self, token: str, scheme: str = "Bearer") -> None:
        """设置认证 token。"""
        self._session.headers["Authorization"] = f"{scheme} {token}"

    def clear_headers(self) -> None:
        """清除所有自定义请求头，恢复默认。"""
        self._session.headers.clear()
        self._session.headers.update(self.config.headers)

    def close(self) -> None:
        """关闭 session，释放连接。"""
        self._session.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def __repr__(self) -> str:
        return f"<HTTPClient base_url={self.config.base_url}>"
