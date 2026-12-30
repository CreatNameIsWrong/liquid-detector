# -*- coding: utf-8 -*-
"""检测记录导出（CSV，UTF-8 BOM，Excel 可直接打开）。"""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Any, Iterable

from .services import format_height, format_text

CSV_HEADERS = ["检测时间", "批次号", "高度", "颜色", "状态", "配方", "判定", "判定说明", "错误信息"]


def row_to_csv(row: dict[str, Any]) -> list[str]:
    error = row.get("error_message") or ""
    reason = row.get("judgement_reason") or ""
    recipe_name = row.get("recipe_name") or ""
    judgement = row.get("judgement") or ""
    return [
        format_text(row.get("detected_at")),
        format_text(row.get("batch_no")),
        format_height(row.get("height")),
        format_text(row.get("color")),
        format_text(row.get("status")),
        format_text(recipe_name),
        format_text(judgement or "未判定"),
        str(reason) if str(reason).strip() else "",
        str(error) if str(error).strip() else "",
    ]


def export_csv(rows: Iterable[dict[str, Any]], path: str | Path) -> int:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with target.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(CSV_HEADERS)
        for row in rows:
            writer.writerow(row_to_csv(row))
            count += 1
    return count
