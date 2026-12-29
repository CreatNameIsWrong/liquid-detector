# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import socket
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from liquid_detector.models.algorithm import (
    AlgorithmResult,
    HttpAlgorithmClient,
    parse_algorithm_response,
    validate_algorithm_data,
)
from liquid_detector.models.errors import (
    AlgorithmConnectionError,
    AlgorithmResponseError,
    AlgorithmTimeoutError,
    InvalidAlgorithmDataError,
)
from liquid_detector.models.mock_service import MockAlgorithmServer


@pytest.mark.parametrize(
    "data,expected",
    [
        ({"height": 15, "color": "无色", "status": "正常"}, AlgorithmResult(15.0, "无色", "正常")),
        ({"height": 0.0, "color": " 淡黄色 ", "status": "异常"}, AlgorithmResult(0.0, "淡黄色", "异常")),
        ({"height": 3.25, "color": "浅蓝色", "status": "正常"}, AlgorithmResult(3.25, "浅蓝色", "正常")),
    ],
)
def test_validate_algorithm_data_accepts_valid(data, expected):
    assert validate_algorithm_data(data) == expected


@pytest.mark.parametrize(
    "data",
    [
        None,
        [],
        {},
        {"color": "无色", "status": "正常"},
        {"height": 1.0, "status": "正常"},
        {"height": 1.0, "color": "无色"},
        {"height": True, "color": "无色", "status": "正常"},
        {"height": -0.1, "color": "无色", "status": "正常"},
        {"height": float("nan"), "color": "无色", "status": "正常"},
        {"height": float("inf"), "color": "无色", "status": "正常"},
        {"height": "12.3", "color": "无色", "status": "正常"},
        {"height": 1.0, "color": "", "status": "正常"},
        {"height": 1.0, "color": "   ", "status": "正常"},
        {"height": 1.0, "color": 123, "status": "正常"},
        {"height": 1.0, "color": "无色", "status": "未知"},
        {"height": 1.0, "color": "无色", "status": None},
    ],
)
def test_validate_algorithm_data_rejects_invalid(data):
    with pytest.raises(InvalidAlgorithmDataError):
        validate_algorithm_data(data)


def test_parse_response_variants():
    payload = {
        "code": 0,
        "message": "ok",
        "data": {"height": 15.0, "color": "无色", "status": "正常"},
    }
    assert parse_algorithm_response(payload) == AlgorithmResult(15.0, "无色", "正常")
    assert parse_algorithm_response(json.dumps(payload)) == AlgorithmResult(15.0, "无色", "正常")
    assert parse_algorithm_response(json.dumps(payload).encode("utf-8")) == AlgorithmResult(15.0, "无色", "正常")
    with pytest.raises(AlgorithmResponseError, match="不是合法 JSON"):
        parse_algorithm_response("not-json")
    with pytest.raises(AlgorithmResponseError, match="必须是 JSON 对象"):
        parse_algorithm_response("[]")
    with pytest.raises(AlgorithmResponseError, match="缺少 code"):
        parse_algorithm_response({"data": payload["data"]})
    with pytest.raises(AlgorithmResponseError, match="业务忙"):
        parse_algorithm_response({"code": 7, "message": "业务忙", "data": payload["data"]})
    with pytest.raises(InvalidAlgorithmDataError, match="缺少 data"):
        parse_algorithm_response({"code": 0, "message": "ok"})
    with pytest.raises(InvalidAlgorithmDataError):
        parse_algorithm_response({"code": 0, "message": "ok", "data": {"height": -1, "color": "无色", "status": "正常"}})


def test_mock_server_end_to_end_and_cycle():
    server = MockAlgorithmServer()
    url = server.start()
    try:
        with urllib.request.urlopen(url + "/health", timeout=3) as response:
            assert json.loads(response.read().decode("utf-8")) == {"status": "ok"}
        client = HttpAlgorithmClient(url, timeout=3)
        results = [client.detect(b"fake-jpeg-bytes") for _ in range(4)]
        assert results[0] == AlgorithmResult(15.0, "无色", "正常")
        assert results[1] == AlgorithmResult(32.5, "淡黄色", "正常")
        assert results[2] == AlgorithmResult(8.2, "浅蓝色", "正常")
        assert results[3] == AlgorithmResult(41.7, "淡黄色", "异常")
        assert server.base_url == url
        assert server.running
    finally:
        server.stop()
    assert not server.running


class _MiniHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):  # noqa: A002
        pass

    def _send(self, status: int, payload: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        try:
            self.wfile.write(payload)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        self.rfile.read(length)
        path = self.path
        if path.startswith("/slow/"):
            time.sleep(0.3)
            self._send(200, b'{"code":0,"message":"ok","data":{"height":1,"color":"x","status":"normal"}}')
        elif path.startswith("/badjson/"):
            self._send(200, b"not-json")
        elif path.startswith("/http500/"):
            self._send(500, '{"code":500,"message":"服务器内部错误"}'.encode("utf-8"))
        elif path.startswith("/failcode/"):
            self._send(200, '{"code":7,"message":"算法忙"}'.encode("utf-8"))
        else:
            self._send(200, b'{"code":0,"message":"ok","data":{"height":2.5,"color":"red","status":"normal"}}')


@pytest.fixture
def mini_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _MiniHandler)
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()
    thread.join(timeout=2)


def test_http_errors_and_connection_refused(mini_server, monkeypatch):
    with pytest.raises(AlgorithmResponseError, match="HTTP 500"):
        HttpAlgorithmClient(mini_server + "/http500", timeout=2).detect(b"jpeg")
    with pytest.raises(AlgorithmResponseError, match="不是合法 JSON"):
        HttpAlgorithmClient(mini_server + "/badjson", timeout=2).detect(b"jpeg")
    with pytest.raises(AlgorithmResponseError, match="算法忙"):
        HttpAlgorithmClient(mini_server + "/failcode", timeout=2).detect(b"jpeg")
    with pytest.raises(InvalidAlgorithmDataError):
        HttpAlgorithmClient(mini_server + "/ok", timeout=2).detect(b"jpeg")

    def refuse(*args, **kwargs):
        raise urllib.error.URLError(ConnectionRefusedError(10061, "connection refused"))

    monkeypatch.setattr(
        "liquid_detector.models.algorithm.urllib.request.urlopen", refuse
    )
    with pytest.raises(AlgorithmConnectionError, match="无法连接算法服务"):
        HttpAlgorithmClient(mini_server + "/ok", timeout=0.5).detect(b"jpeg")


def test_http_timeout(mini_server):
    with pytest.raises(AlgorithmTimeoutError, match="超时"):
        HttpAlgorithmClient(mini_server + "/slow", timeout=0.05).detect(b"jpeg")
