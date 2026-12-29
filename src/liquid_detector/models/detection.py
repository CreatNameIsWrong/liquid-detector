# -*- coding: utf-8 -*-
"""检测循环：worker 线程只做取图/调用算法/发事件，绝不触碰 UI 与数据库。"""
from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from .algorithm import AlgorithmResult
from .errors import (
    AlgorithmError,
    InvalidAlgorithmDataError,
)
from .image_sources import ImageFrame, ImageSource

log = logging.getLogger(__name__)

DEFAULT_POLL_INTERVAL_SECONDS = 0.01  # 10ms
DEFAULT_ACQUIRE_TIMEOUT_SECONDS = 10.0


@dataclass(frozen=True)
class DetectionEvent:
    kind: str  # phase | image | result | error | ended
    payload: Any = None


@dataclass(frozen=True)
class ErrorInfo:
    category: str  # acquisition | algorithm | invalid_data
    message: str
    frame: ImageFrame | None = None


class DetectionSession:
    """一次“开始→停止”的检测会话。

    正常结果发出 result 后会暂停，等待 Controller 调用 resume() 才进入下一轮；
    这样 UI 可以在保存/展示/异常弹窗后再开始下一轮。出错则自动结束。
    """

    def __init__(
        self,
        source: ImageSource,
        client: Any,
        emit: Callable[[DetectionEvent], None],
        poll_interval: float = DEFAULT_POLL_INTERVAL_SECONDS,
        acquire_timeout: float = DEFAULT_ACQUIRE_TIMEOUT_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.source = source
        self.client = client
        self.emit = emit
        self.poll_interval = float(poll_interval)
        self.acquire_timeout = float(acquire_timeout)
        self._clock = clock
        self.stop_event = threading.Event()
        self.resume_event = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread is not None:
            raise RuntimeError("session already started")
        self._thread = threading.Thread(
            target=self._run, daemon=True, name="detection-session"
        )
        self._thread.start()

    def request_stop(self) -> None:
        self.stop_event.set()
        self.resume_event.set()

    def resume(self) -> None:
        self.resume_event.set()

    def is_alive(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def _acquire(self) -> ImageFrame | None:
        deadline = self._clock() + self.acquire_timeout
        while not self.stop_event.is_set():
            try:
                frame = self.source.capture()
            except Exception as exc:  # noqa: BLE001 - 单次取图异常继续重试
                log.warning("获取图像失败（将重试）：%s", exc)
                frame = None
            if frame is not None:
                return frame
            if self._clock() >= deadline:
                return None
            self.stop_event.wait(self.poll_interval)
        return None

    def _emit(self, kind: str, payload: Any = None) -> None:
        self.emit(DetectionEvent(kind, payload))

    def _run(self) -> None:
        try:
            while not self.stop_event.is_set():
                self._emit("phase", "acquiring")
                frame = self._acquire()
                if self.stop_event.is_set():
                    break
                if frame is None:
                    self._emit(
                        "error",
                        ErrorInfo(
                            "acquisition",
                            f"超过 {self.acquire_timeout:g} 秒未获取到图像，请检查图像源。",
                            None,
                        ),
                    )
                    break
                self._emit("image", frame)
                self._emit("phase", "detecting")
                try:
                    result: AlgorithmResult = self.client.detect(frame.jpeg_bytes)
                except InvalidAlgorithmDataError as exc:
                    self._emit("error", ErrorInfo("invalid_data", str(exc), frame))
                    break
                except AlgorithmError as exc:
                    log.warning("算法服务异常：%s", exc)
                    self._emit("error", ErrorInfo("algorithm", str(exc), frame))
                    break
                except Exception as exc:  # noqa: BLE001 - 未知异常必须回到主线程提示
                    log.exception("检测过程未知异常")
                    self._emit(
                        "error",
                        ErrorInfo("algorithm", f"检测过程发生未知错误：{exc}", frame),
                    )
                    break

                # 先清 resume 再发 result：Controller 收到 result 后才可能调用 resume()。
                # 若此前 request_stop 已置位，则直接退出，避免丢失唤醒。
                self.resume_event.clear()
                self._emit("result", (frame, result))
                if self.stop_event.is_set():
                    break
                self.resume_event.wait()
                if self.stop_event.is_set():
                    break
        finally:
            self._emit("ended", None)
