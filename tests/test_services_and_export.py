# -*- coding: utf-8 -*-
from __future__ import annotations

from datetime import datetime

import pytest

from liquid_detector.models.errors import ValidationError
from liquid_detector.models.exporter import CSV_HEADERS, export_csv, row_to_csv
from liquid_detector.models.services import (
    format_height,
    format_text,
    now_iso,
    subtract_months,
    validate_batch_no,
)


def test_batch_no_validation():
    assert validate_batch_no("  批次-001_A  ") == "批次-001_A"
    assert validate_batch_no("abc_123") == "abc_123"
    for bad in ("", "   ", "有 空格", "a" * 33, "批次#1", "a/b"):
        with pytest.raises(ValidationError):
            validate_batch_no(bad)


def test_formatting_and_time_helpers():
    assert format_height(15.0) == "15"
    assert format_height(32.5) == "32.5"
    assert format_height(None) == "—"
    assert format_text(None) == "—"
    assert format_text("  ") == "—"
    assert format_text("淡黄色") == "淡黄色"
    assert now_iso(datetime(2026, 12, 28, 9, 8, 7)) == "2026-12-28 09:08:07"
    assert subtract_months(datetime(2026, 8, 31, 12, 0), 6) == datetime(2026, 2, 28, 12, 0)
    assert subtract_months(datetime(2024, 8, 31, 12, 0), 6) == datetime(2024, 2, 29, 12, 0)
    assert subtract_months(datetime(2026, 1, 15, 8, 30), 6) == datetime(2025, 7, 15, 8, 30)
    assert subtract_months(datetime(2026, 3, 31), 1) == datetime(2026, 2, 28)


def test_export_csv_and_bom(tmp_path):
    rows = [
        {
            "detected_at": "2026-12-28 10:00:00",
            "batch_no": "B001",
            "height": 15.0,
            "color": "无色",
            "status": "正常",
            "error_message": "",
            "recipe_name": "标准A",
            "judgement": "合格",
            "judgement_reason": "",
        },
        {
            "detected_at": "2026-12-28 10:00:01",
            "batch_no": "B001",
            "height": None,
            "color": None,
            "status": "异常",
            "error_message": "无法连接算法服务",
            "recipe_name": "标准A",
            "judgement": "",
            "judgement_reason": "",
        },
        {
            "detected_at": "2026-12-28 10:00:02",
            "batch_no": "B001",
            "height": 21.0,
            "color": "淡黄色",
            "status": "正常",
            "error_message": "",
            "recipe_name": "标准A",
            "judgement": "不合格",
            "judgement_reason": "高度超出公差（合格范围 19 ~ 21）",
        },
    ]
    path = tmp_path / "out" / "records.csv"
    count = export_csv(rows, path)
    assert count == 3
    raw = path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")
    text = raw.decode("utf-8-sig")
    lines = text.splitlines()
    assert lines[0] == ",".join(CSV_HEADERS)
    assert lines[1] == "2026-12-28 10:00:00,B001,15,无色,正常,标准A,合格,,"
    assert lines[2] == "2026-12-28 10:00:01,B001,—,—,异常,标准A,未判定,,无法连接算法服务"
    assert lines[3].startswith("2026-12-28 10:00:02,B001,21,淡黄色,正常,标准A,不合格,")
    assert "高度超出公差" in lines[3]
    assert row_to_csv(rows[1]) == [
        "2026-12-28 10:00:01",
        "B001",
        "—",
        "—",
        "异常",
        "标准A",
        "未判定",
        "",
        "无法连接算法服务",
    ]
