# -*- coding: utf-8 -*-
"""内置模拟算法服务：真实的本机 HTTP REST 服务，便于后续替换为远程服务。"""
from __future__ import annotations

import json
import logging
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlparse

log = logging.getLogger(__name__)

DETECT_PATH = "/api/v1/detect"
HEALTH_PATH = "/health"

# 固定循环，方便演示与自动化测试：每 4 轮出现一次有效的“异常”检测结果
DEFAULT_CYCLE: tuple[tuple[float, str, str], ...] = (
    (15.0, "无色", "正常"),
    (32.5, "淡黄色", "正常"),
    (8.2, "浅蓝色", "正常"),
    (41.7, "淡黄色", "异常"),
    (23.4, "无色", "正常"),
    (56.1, "浅绿色", "正常"),
)


class MockResultCycle:
    def __init__(self, results: tuple[tuple[float, str, str], ...] | None = None):
        self._results = results or DEFAULT_CYCLE
        self._index = 0
        self._lock = threading.Lock()

    def next_result(self) -> dict[str, Any]:
        with self._lock:
            height, color, status = self._results[self._index % len(self._results)]
            self._index += 1
        return {"height": height, "color": color, "status": status}

    def reset(self) -> None:
        with self._lock:
            self._index = 0


class _MockHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, server_address, handler_cls, state: MockResultCycle):
        super().__init__(server_address, handler_cls)
        self.state = state


class _MockHandler(BaseHTTPRequestHandler):
    server_version = "LiquidDetectorMock/1.0"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        log.debug("mock service: " + format, *args)

    def _send_json(self, status: int, body: dict[str, Any]) -> None:
        raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Connection", "close")
        self.end_headers()
        try:
            self.wfile.write(raw)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self) -> None:  # noqa: N802
        if urlparse(self.path).path == HEALTH_PATH:
            self._send_json(200, {"status": "ok"})
            return
        self._send_json(404, {"code": 404, "message": "接口路径不存在"})

    def do_POST(self) -> None:  # noqa: N802
        if urlparse(self.path).path != DETECT_PATH:
            self._send_json(404, {"code": 404, "message": "接口路径不存在"})
            return
        content_type = self.headers.get("Content-Type", "")
        if not content_type.lower().startswith("multipart/form-data"):
            self._send_json(400, {"code": 400, "message": "请求必须为 multipart/form-data"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length <= 0:
            self._send_json(400, {"code": 400, "message": "请求体为空"})
            return
        if length > 64 * 1024 * 1024:
            self._send_json(413, {"code": 413, "message": "图片过大"})
            return
        body = self.rfile.read(length)
        if b'name="image"' not in body or b"Content-Type: image/jpeg" not in body:
            self._send_json(422, {"code": 422, "message": "缺少 image 图片字段"})
            return
        state: MockResultCycle = self.server.state  # type: ignore[attr-defined]
        result = state.next_result()
        self._send_json(200, {"code": 0, "message": "ok", "data": result})


class MockAlgorithmServer:
    """可启动/停止的本机 mock 算法服务；port=0 自动分配空闲端口。"""

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 0,
        state: MockResultCycle | None = None,
    ):
        self.host = host
        self.port = port
        self.state = state or MockResultCycle()
        self._httpd: _MockHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._base_url = ""

    @property
    def base_url(self) -> str:
        return self._base_url

    @property
    def running(self) -> bool:
        return self._httpd is not None

    def start(self) -> str:
        with self._lock:
            if self._httpd is not None:
                return self._base_url
            httpd = _MockHTTPServer((self.host, self.port), _MockHandler, self.state)
            host, port = httpd.server_address[0], httpd.server_address[1]
            self._httpd = httpd
            self._base_url = f"http://{host}:{port}"
            self._thread = threading.Thread(
                target=httpd.serve_forever,
                kwargs={"poll_interval": 0.1},
                daemon=True,
                name="mock-algorithm-server",
            )
            self._thread.start()
            log.info("内置模拟算法服务已启动：%s", self._base_url)
            return self._base_url

    def stop(self) -> None:
        with self._lock:
            httpd, thread = self._httpd, self._thread
            self._httpd = None
            self._thread = None
        if httpd is not None:
            try:
                httpd.shutdown()
            except Exception:
                pass
            try:
                httpd.server_close()
            except Exception:
                pass
            if thread is not None and thread.is_alive():
                thread.join(timeout=2.0)
        log.info("内置模拟算法服务已停止。")
