# -*- coding: utf-8 -*-
"""算法服务接口：HTTP REST（multipart 上传 JPG，JSON 返回）。"""
from __future__ import annotations

import json
import logging
import math
import socket
import urllib.error
import urllib.request
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from .errors import (
    AlgorithmConnectionError,
    AlgorithmError,
    AlgorithmResponseError,
    AlgorithmTimeoutError,
    InvalidAlgorithmDataError,
)

log = logging.getLogger(__name__)

DETECT_PATH = "/api/v1/detect"
VALID_STATUSES = ("正常", "异常")


@dataclass(frozen=True)
class AlgorithmResult:
    height: float
    color: str
    status: str


def validate_algorithm_data(data: Any) -> AlgorithmResult:
    """严格校验算法返回的三项业务数据。"""
    if not isinstance(data, Mapping):
        raise InvalidAlgorithmDataError("算法返回的 data 不是对象。")
    missing = [key for key in ("height", "color", "status") if key not in data]
    if missing:
        raise InvalidAlgorithmDataError("算法返回数据缺少字段：" + "、".join(missing))

    height = data["height"]
    if (
        isinstance(height, bool)
        or not isinstance(height, (int, float))
        or not math.isfinite(float(height))
        or float(height) < 0
    ):
        raise InvalidAlgorithmDataError("算法返回的高度必须是非负数字。")

    color = data["color"]
    if not isinstance(color, str) or not color.strip():
        raise InvalidAlgorithmDataError("算法返回的颜色不能为空。")

    status = data["status"]
    if not isinstance(status, str) or status not in VALID_STATUSES:
        raise InvalidAlgorithmDataError("算法返回的状态只能是“正常”或“异常”。")

    return AlgorithmResult(height=float(height), color=color.strip(), status=status)


def parse_algorithm_response(payload: bytes | str | Mapping[str, Any]) -> AlgorithmResult:
    """解析服务响应：{"code": 0, "message": "...", "data": {...}}。"""
    if isinstance(payload, (bytes, bytearray)):
        try:
            text = bytes(payload).decode("utf-8")
        except UnicodeDecodeError as exc:
            raise AlgorithmResponseError("算法服务响应不是有效的 UTF-8 文本。") from exc
        payload = text
    if isinstance(payload, str):
        try:
            obj = json.loads(payload)
        except json.JSONDecodeError as exc:
            raise AlgorithmResponseError("算法服务返回的不是合法 JSON。") from exc
    elif isinstance(payload, Mapping):
        obj = dict(payload)
    else:
        raise AlgorithmResponseError("算法服务响应格式错误。")

    if not isinstance(obj, dict):
        raise AlgorithmResponseError("算法服务响应必须是 JSON 对象。")
    if "code" not in obj:
        raise AlgorithmResponseError("算法服务响应缺少 code 字段。")
    if obj.get("code") != 0:
        message = str(obj.get("message") or "未知错误").strip()
        raise AlgorithmResponseError(f"算法服务返回失败（code={obj.get('code')}）：{message}")
    if "data" not in obj:
        raise InvalidAlgorithmDataError("算法返回数据缺少 data 字段。")
    return validate_algorithm_data(obj["data"])


def _encode_multipart(image_bytes: bytes, filename: str, boundary: str) -> bytes:
    safe_name = filename.replace('"', "").replace("\r", "").replace("\n", "") or "capture.jpg"
    header = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="image"; filename="{safe_name}"\r\n'
        "Content-Type: image/jpeg\r\n"
        "\r\n"
    ).encode("utf-8")
    footer = f"\r\n--{boundary}--\r\n".encode("ascii")
    return header + image_bytes + footer


class HttpAlgorithmClient:
    """通过 HTTP POST /api/v1/detect 上传一帧 JPG 并解析返回。"""

    def __init__(self, base_url: str, api_key: str = "", timeout: float = 10.0):
        base = (base_url or "").strip().rstrip("/")
        if not base:
            raise ValueError("算法服务地址不能为空。")
        self.base_url = base
        self.endpoint = base + DETECT_PATH
        self.api_key = (api_key or "").strip()
        self.timeout = float(timeout)

    def detect(self, image_bytes: bytes, filename: str = "capture.jpg") -> AlgorithmResult:
        if not image_bytes:
            raise InvalidAlgorithmDataError("图像数据为空，无法发送给算法服务。")
        boundary = "----LiquidDetector" + uuid.uuid4().hex
        body = _encode_multipart(image_bytes, filename, boundary)
        headers = {
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Accept": "application/json",
            "Content-Length": str(len(body)),
        }
        if self.api_key:
            headers["X-API-Key"] = self.api_key
        request = urllib.request.Request(
            self.endpoint, data=body, headers=headers, method="POST"
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                raw = response.read()
        except urllib.error.HTTPError as exc:
            detail = ""
            try:
                raw_detail = exc.read()
                parsed = json.loads(raw_detail.decode("utf-8"))
                if isinstance(parsed, dict):
                    detail = str(parsed.get("message") or "").strip()
            except Exception:
                detail = ""
            suffix = f"：{detail}" if detail else ""
            raise AlgorithmResponseError(f"算法服务返回 HTTP {exc.code}{suffix}") from exc
        except (socket.timeout, TimeoutError) as exc:
            raise AlgorithmTimeoutError(
                f"算法服务请求超时（{self.timeout:g} 秒）。"
            ) from exc
        except urllib.error.URLError as exc:
            reason = exc.reason
            if isinstance(reason, (socket.timeout, TimeoutError)):
                raise AlgorithmTimeoutError(
                    f"算法服务请求超时（{self.timeout:g} 秒）。"
                ) from exc
            raise AlgorithmConnectionError(f"无法连接算法服务：{reason}") from exc
        except OSError as exc:
            raise AlgorithmConnectionError(f"算法服务通信失败：{exc}") from exc

        try:
            return parse_algorithm_response(raw)
        except AlgorithmError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise AlgorithmResponseError(f"解析算法服务响应失败：{exc}") from exc
