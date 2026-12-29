# -*- coding: utf-8 -*-
from __future__ import annotations

from datetime import datetime, timedelta


def _insert(repo, **overrides):
    data = {
        "detected_at": "2026-12-28 10:00:00",
        "batch_no": "B001",
        "height": 15.0,
        "color": "无色",
        "status": "正常",
        "error_message": "",
    }
    data.update(overrides)
    return repo.insert(**data)


def test_insert_latest_order_and_limit(detection_repo):
    start = datetime(2026, 12, 28, 10, 0, 0)
    ids = []
    for i in range(1, 26):
        stamp = (start + timedelta(seconds=i)).strftime("%Y-%m-%d %H:%M:%S")
        ids.append(_insert(detection_repo, detected_at=stamp, height=float(i)))
    latest = detection_repo.latest(20)
    assert len(latest) == 20
    assert latest[0]["id"] == ids[-1]
    assert latest[-1]["id"] == ids[5]


def test_filters_date_batch_color_status_and_failures(detection_repo):
    _insert(detection_repo, detected_at="2026-10-01 00:00:00", batch_no="A_1", height=10.0, color="红色")
    _insert(detection_repo, detected_at="2026-10-15 23:59:59", batch_no="A%2", height=20.0, color="淡黄色")
    _insert(
        detection_repo,
        detected_at="2026-11-01 12:00:00",
        batch_no="B003",
        height=None,
        color=None,
        status="异常",
        error_message="无法连接算法服务",
    )

    rows, total, page = detection_repo.query_page(
        {"start_date": "2026-10-15", "end_date": "2026-10-15"}
    )
    assert total == 1 and page == 1
    assert rows[0]["batch_no"] == "A%2"

    rows, total, _ = detection_repo.query_page({"batch": "_"})
    assert total == 1 and rows[0]["batch_no"] == "A_1"
    rows, total, _ = detection_repo.query_page({"batch": "%"})
    assert total == 1 and rows[0]["batch_no"] == "A%2"

    rows, total, _ = detection_repo.query_page({"color": "黄"})
    assert total == 1 and rows[0]["color"] == "淡黄色"
    rows, total, _ = detection_repo.query_page({"status": "异常"})
    assert total == 1 and rows[0]["batch_no"] == "B003"
    assert rows[0]["error_message"] == "无法连接算法服务"
    rows, total, _ = detection_repo.query_page({"status": "全部"})
    assert total == 3


def test_pagination_clamps_page(detection_repo):
    for i in range(5):
        _insert(
            detection_repo,
            detected_at=f"2026-12-28 10:00:{i:02d}",
            batch_no=f"P{i}",
        )
    rows, total, page = detection_repo.query_page({}, page=2, page_size=2)
    assert total == 5 and page == 2 and len(rows) == 2
    assert rows[0]["batch_no"] == "P2"
    rows, total, page = detection_repo.query_page({}, page=99, page_size=2)
    assert page == 3 and len(rows) == 1
    rows, total, page = detection_repo.query_page({}, page=0, page_size=2)
    assert page == 1 and len(rows) == 2


def test_export_rows_and_purge(detection_repo):
    _insert(detection_repo, detected_at="2025-01-01 00:00:00", batch_no="old")
    _insert(detection_repo, detected_at="2026-06-20 00:00:00", batch_no="keep")
    _insert(detection_repo, detected_at="2026-07-01 00:00:00", batch_no="cutoff")
    removed = detection_repo.purge_before("2026-06-21 00:00:00")
    assert removed == 2
    remaining = detection_repo.list_for_export({})
    assert [r["batch_no"] for r in remaining] == ["cutoff"]
    assert detection_repo.count() == 1
