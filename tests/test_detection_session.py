# -*- coding: utf-8 -*-
from __future__ import annotations

import queue
import threading
import time

import pytest

from liquid_detector.models.algorithm import AlgorithmResult
from liquid_detector.models.detection import DetectionSession
from liquid_detector.models.errors import (
    AlgorithmConnectionError,
    AlgorithmTimeoutError,
    InvalidAlgorithmDataError,
)
from liquid_detector.models.image_sources import ImageFrame


def _frame(tag="x"):
    return ImageFrame(jpeg_bytes=b"jpeg-" + tag.encode(), width=10, height=10, source="fake", origin=tag)


class FakeSource:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.calls = 0

    def capture(self):
        self.calls += 1
        if not self.outcomes:
            return None
        item = self.outcomes.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class FakeClient:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.calls = 0

    def detect(self, image_bytes):
        self.calls += 1
        item = self.outcomes.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def _get_until(q, kind, timeout=2.0):
    events = []
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            event = q.get(timeout=0.05)
        except queue.Empty:
            continue
        events.append(event)
        if event.kind == kind:
            return events
    raise AssertionError(f"没有在 {timeout}s 内收到 {kind}，已收到 {[e.kind for e in events]}")


def test_round_pause_resume_and_stop():
    result1 = AlgorithmResult(1.0, "无色", "正常")
    result2 = AlgorithmResult(2.0, "浅蓝色", "正常")
    q = queue.Queue()
    session = DetectionSession(
        FakeSource([_frame("1"), _frame("2")]),
        FakeClient([result1, result2]),
        q.put,
        poll_interval=0.001,
        acquire_timeout=0.2,
    )
    session.start()
    events = _get_until(q, "result")
    assert [e.kind for e in events] == ["phase", "image", "phase", "result"]
    frame, result = events[-1].payload
    assert frame.origin == "1" and result == result1
    # 正常结果后 worker 必须暂停等待显式 resume，不能在 UI 处理前进入下一轮
    with pytest.raises(queue.Empty):
        q.get(timeout=0.1)
    session.resume()
    events2 = _get_until(q, "result")
    frame2, result2_got = events2[-1].payload
    assert frame2.origin == "2" and result2_got == result2
    session.request_stop()
    events3 = _get_until(q, "ended")
    assert [e.kind for e in events3] == ["ended"]
    session.request_stop()
    time.sleep(0.05)
    assert not session.is_alive()


def test_stop_during_acquisition_emits_no_error():
    q = queue.Queue()
    session = DetectionSession(
        FakeSource([]), FakeClient([]), q.put, poll_interval=0.01, acquire_timeout=5.0
    )
    session.start()
    first = q.get(timeout=1.0)
    assert first.kind == "phase" and first.payload == "acquiring"
    session.request_stop()
    events = _get_until(q, "ended")
    assert [e.kind for e in events] == ["ended"]


def test_acquisition_timeout_emits_error_and_ends():
    q = queue.Queue()
    session = DetectionSession(
        FakeSource([]), FakeClient([]), q.put, poll_interval=0.005, acquire_timeout=0.05
    )
    session.start()
    events = _get_until(q, "error")
    info = events[-1].payload
    assert info.category == "acquisition"
    assert "未获取到图像" in info.message
    assert info.frame is None
    ended = _get_until(q, "ended")
    assert [e.kind for e in ended] == ["ended"]
    assert not session.is_alive()


@pytest.mark.parametrize(
    "error,category",
    [
        (AlgorithmConnectionError("无法连接算法服务"), "algorithm"),
        (AlgorithmTimeoutError("算法服务请求超时（10 秒）。"), "algorithm"),
        (InvalidAlgorithmDataError("算法返回数据缺少字段：height"), "invalid_data"),
    ],
)
def test_algorithm_errors_emit_error_and_end(error, category):
    q = queue.Queue()
    session = DetectionSession(
        FakeSource([_frame("1")]),
        FakeClient([error]),
        q.put,
        poll_interval=0.001,
        acquire_timeout=0.2,
    )
    session.start()
    events = _get_until(q, "error")
    assert events[-1].payload.category == category
    assert events[-1].payload.frame is not None
    assert events[-1].payload.message == str(error)
    ended = _get_until(q, "ended")
    assert [e.kind for e in ended] == ["ended"]


def test_stop_during_inflight_algorithm_still_emits_result_then_ends():
    started = threading.Event()
    gate = threading.Event()

    class BlockingClient:
        def detect(self, image_bytes):
            started.set()
            gate.wait(2.0)
            return AlgorithmResult(7.0, "淡黄色", "正常")

    q = queue.Queue()
    session = DetectionSession(
        FakeSource([_frame("1")]), BlockingClient(), q.put, poll_interval=0.001, acquire_timeout=0.2
    )
    session.start()
    assert started.wait(1.0)
    session.request_stop()
    gate.set()
    events = _get_until(q, "ended", timeout=3.0)
    kinds = [e.kind for e in events]
    assert "result" in kinds
    assert kinds[-1] == "ended"
    assert session.is_alive() is False or not session.is_alive()
