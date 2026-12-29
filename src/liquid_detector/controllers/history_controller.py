# -*- coding: utf-8 -*-
"""历史记录控制器：筛选校验、分页查询、CSV 导出。"""
from __future__ import annotations

import logging
import math
from datetime import datetime
from tkinter import filedialog, messagebox
from typing import Any, Callable

from ..models.exporter import export_csv
from ..models.repository import DetectionRepository
from ..models.services import format_height, format_text

log = logging.getLogger(__name__)


class HistoryController:
    def __init__(
        self,
        view,
        *,
        conn,
        page_size: int = 50,
        messagebox_module: Any = None,
        filedialog_module: Any = None,
        now_fn: Callable[[], datetime] | None = None,
    ):
        self.view = view
        self.repo = DetectionRepository(conn)
        self.page_size = int(page_size)
        self.messagebox = messagebox_module or messagebox
        self.filedialog = filedialog_module or filedialog
        self._now_fn = now_fn or datetime.now
        self.filters: dict[str, str] = {}
        self.page = 1
        self._total_pages = 1

        self.view.on_history_search = self.search
        self.view.on_history_reset = self.reset
        self.view.on_history_export = self.export
        self.view.on_history_prev = self.prev_page
        self.view.on_history_next = self.next_page
        self.view.on_history_tab = self.refresh
        self.refresh()

    # ------------------------------------------------------------------ 查询
    def _read_and_validate_filters(self) -> dict[str, str] | None:
        filters = self.view.get_history_filters()
        parsed_dates: dict[str, str] = {}
        for key, label in (("start_date", "开始日期"), ("end_date", "结束日期")):
            value = str(filters.get(key, "")).strip()
            if not value:
                continue
            try:
                parsed = datetime.strptime(value, "%Y-%m-%d")
            except ValueError:
                self.messagebox.showwarning(
                    "日期格式错误",
                    f"{label}格式不正确，应为 YYYY-MM-DD，例如 2026-12-28。",
                    parent=self.view.window,
                )
                return None
            parsed_dates[key] = parsed.strftime("%Y-%m-%d")
        if (
            "start_date" in parsed_dates
            and "end_date" in parsed_dates
            and parsed_dates["start_date"] > parsed_dates["end_date"]
        ):
            self.messagebox.showwarning(
                "日期范围错误",
                "开始日期不能晚于结束日期。",
                parent=self.view.window,
            )
            return None
        filters["start_date"] = parsed_dates.get("start_date", "")
        filters["end_date"] = parsed_dates.get("end_date", "")
        return filters

    def search(self) -> None:
        filters = self._read_and_validate_filters()
        if filters is None:
            return
        self.filters = filters
        self.page = 1
        self._load()

    def reset(self) -> None:
        self.view.reset_history_filters()
        self.filters = {}
        self.page = 1
        self._load()

    def refresh(self) -> None:
        self._load()

    def _load(self) -> None:
        rows, total, page = self.repo.query_page(
            self.filters, self.page, self.page_size
        )
        self.page = page
        self._total_pages = max(1, math.ceil(total / self.page_size))
        self.view.set_history_rows([self._display_row(row) for row in rows])
        self.view.set_history_pagination(page, self._total_pages, total)

    def prev_page(self) -> None:
        if self.page > 1:
            self.page -= 1
            self._load()

    def next_page(self) -> None:
        if self.page < self._total_pages:
            self.page += 1
            self._load()

    # ------------------------------------------------------------------ 导出
    def export_to(self, path: str) -> int:
        rows = self.repo.list_for_export(self.filters)
        return export_csv(rows, path)

    def export(self) -> None:
        rows = self.repo.list_for_export(self.filters)
        if not rows:
            self.messagebox.showinfo(
                "导出", "当前筛选条件下没有可导出的记录。", parent=self.view.window
            )
            return
        default_name = f"检测记录_{self._now_fn():%Y%m%d_%H%M%S}.csv"
        path = self.filedialog.asksaveasfilename(
            parent=self.view.window,
            title="导出检测记录",
            defaultextension=".csv",
            initialfile=default_name,
            filetypes=[("CSV 文件", "*.csv"), ("所有文件", "*.*")],
        )
        if not path:
            return
        try:
            count = export_csv(rows, path)
        except OSError as exc:
            log.exception("导出 CSV 失败")
            self.messagebox.showerror(
                "导出失败", f"写入文件失败：\n{exc}", parent=self.view.window
            )
            return
        self.messagebox.showinfo(
            "导出成功",
            f"已导出 {count} 条记录到：\n{path}",
            parent=self.view.window,
        )
        log.info("已导出检测记录 %s 条到 %s", count, path)

    @staticmethod
    def _display_row(row: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": row["id"],
            "detected_at": format_text(row.get("detected_at")),
            "batch_no": format_text(row.get("batch_no")),
            "height": format_height(row.get("height")),
            "color": format_text(row.get("color")),
            "status": format_text(row.get("status")),
            "error_message": row.get("error_message") or "",
        }
