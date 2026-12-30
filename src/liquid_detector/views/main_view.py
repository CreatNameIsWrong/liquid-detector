# -*- coding: utf-8 -*-
"""主窗口 View：只负责控件、布局与展示，菜单/业务/SQL 均在 Controller/Model。"""
from __future__ import annotations

import io
import logging
import tkinter as tk
from typing import Any

from PIL import Image, ImageTk

from ..common.ui import center_window, set_window_icon
from .common import build_ui

log = logging.getLogger(__name__)

PREVIEW_PLACEHOLDER = "暂无图像\n点击“开始检测”后显示原始图像"
STAGE_STYLES = {
    "idle": "StageIdle.TLabel",
    "info": "StageInfo.TLabel",
    "success": "StageSuccess.TLabel",
    "error": "StageError.TLabel",
}


class MainView:
    def __init__(self, root: tk.Tk):
        self.root = root
        # 由 Controller 注入的回调
        self.on_start = None
        self.on_stop = None
        self.on_settings = None
        self.on_users = None
        self.on_recipes = None
        self.on_change_password = None
        self.on_logout = None
        self.on_history_search = None
        self.on_history_reset = None
        self.on_history_export = None
        self.on_history_prev = None
        self.on_history_next = None
        self.on_history_tab = None

        self.builder = build_ui("main.ui")
        self.window: tk.Toplevel = self.builder.get_object("mainwindow", root)
        self.builder.connect_callbacks(self)
        self.window.withdraw()

        # ---- 控件引用 ----
        self.main_root = self.builder.get_object("main_root", root)
        self.header_frame = self.builder.get_object("header_frame", root)
        self.user_label = self.builder.get_object("user_label", root)
        self.change_password_button = self.builder.get_object("change_password_button", root)
        self.users_button = self.builder.get_object("users_button", root)
        self.recipes_button = self.builder.get_object("recipes_button", root)
        self.settings_button = self.builder.get_object("settings_button", root)
        self.logout_button = self.builder.get_object("logout_button", root)
        self.notebook = self.builder.get_object("notebook", root)
        self.detection_tab = self.builder.get_object("detection_tab", root)
        self.control_card = self.builder.get_object("control_card", root)
        self.control_left = self.builder.get_object("control_left", root)
        self.control_right = self.builder.get_object("control_right", root)
        self.runtime_label = self.builder.get_object("runtime_label", root)
        self.batch_entry = self.builder.get_object("batch_entry", root)
        self.recipe_combo = self.builder.get_object("recipe_combo", root)
        self.start_button = self.builder.get_object("start_button", root)
        self.stop_button = self.builder.get_object("stop_button", root)
        self.detection_content = self.builder.get_object("detection_content", root)
        self.preview_card = self.builder.get_object("preview_card", root)
        self.preview_area = self.builder.get_object("preview_area", root)
        self.preview_label = self.builder.get_object("preview_label", root)
        self.result_card = self.builder.get_object("result_card", root)
        self.stage_label = self.builder.get_object("stage_label", root)
        self.height_value_label = self.builder.get_object("height_value_label", root)
        self.color_value_label = self.builder.get_object("color_value_label", root)
        self.status_value_label = self.builder.get_object("status_value_label", root)
        self.judgement_value_label = self.builder.get_object("judgement_value_label", root)
        self.latest_tree_frame = self.builder.get_object("latest_tree_frame", root)
        self.latest_tree = self.builder.get_object("latest_tree", root)
        self.latest_vscroll = self.builder.get_object("latest_vscroll", root)
        self.latest_empty_label = self.builder.get_object("latest_empty_label", root)
        self.history_tab = self.builder.get_object("history_tab", root)
        self.history_filter_card = self.builder.get_object("history_filter_card", root)
        self.start_date_entry = self.builder.get_object("start_date_entry", root)
        self.end_date_entry = self.builder.get_object("end_date_entry", root)
        self.batch_filter_entry = self.builder.get_object("batch_filter_entry", root)
        self.color_filter_entry = self.builder.get_object("color_filter_entry", root)
        self.status_filter_combo = self.builder.get_object("status_filter_combo", root)
        self.history_search_button = self.builder.get_object("history_search_button", root)
        self.history_reset_button = self.builder.get_object("history_reset_button", root)
        self.history_export_button = self.builder.get_object("history_export_button", root)
        self.history_table_card = self.builder.get_object("history_table_card", root)
        self.history_total_label = self.builder.get_object("history_total_label", root)
        self.history_tree_frame = self.builder.get_object("history_tree_frame", root)
        self.history_tree = self.builder.get_object("history_tree", root)
        self.history_vscroll = self.builder.get_object("history_vscroll", root)
        self.history_hscroll = self.builder.get_object("history_hscroll", root)
        self.history_empty_label = self.builder.get_object("history_empty_label", root)
        self.history_prev_button = self.builder.get_object("history_prev_button", root)
        self.history_next_button = self.builder.get_object("history_next_button", root)
        self.history_page_label = self.builder.get_object("history_page_label", root)
        self.status_label = self.builder.get_object("status_label", root)

        # ---- tk 变量（全部挂在实例上，避免 GC）----
        self.batch_var = tk.StringVar(master=self.window, value="")
        self.recipe_var = tk.StringVar(master=self.window, value="不使用配方")
        self.start_date_var = tk.StringVar(master=self.window, value="")
        self.end_date_var = tk.StringVar(master=self.window, value="")
        self.batch_filter_var = tk.StringVar(master=self.window, value="")
        self.color_filter_var = tk.StringVar(master=self.window, value="")
        self.status_filter_var = tk.StringVar(master=self.window, value="全部")

        self.batch_entry.configure(textvariable=self.batch_var)
        self.recipe_combo.configure(
            values=("不使用配方",),
            textvariable=self.recipe_var,
            state="readonly",
        )
        self.start_date_entry.configure(textvariable=self.start_date_var)
        self.end_date_entry.configure(textvariable=self.end_date_var)
        self.batch_filter_entry.configure(textvariable=self.batch_filter_var)
        self.color_filter_entry.configure(textvariable=self.color_filter_var)
        self.status_filter_combo.configure(
            values=("全部", "正常", "异常"),
            textvariable=self.status_filter_var,
            state="readonly",
        )

        # ---- 滚动条联动 ----
        self.latest_tree.configure(yscrollcommand=self.latest_vscroll.set)
        self.latest_vscroll.configure(command=self.latest_tree.yview)
        self.history_tree.configure(
            yscrollcommand=self.history_vscroll.set,
            xscrollcommand=self.history_hscroll.set,
        )
        self.history_vscroll.configure(command=self.history_tree.yview)
        self.history_hscroll.configure(command=self.history_tree.xview)
        # 列宽在最小窗口宽度下仍可完整显示，隐藏水平滚动条让界面更干净
        self.history_hscroll.grid_remove()

        # ---- 斑马纹与异常行提示色 ----
        for tree in (self.latest_tree, self.history_tree):
            tree.tag_configure("odd", background="#f8fafc")
            tree.tag_configure("even", background="#ffffff")
            tree.tag_configure("abnormal", foreground="#b91c1c")

        self._preview_photo = None
        self._preview_bytes: bytes | None = None
        self._configure_layout()

        # ---- 事件绑定（纯展示交互）----
        self.notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)
        self.batch_entry.bind("<Return>", lambda _event: self._invoke(self.on_start))
        for entry in (self.start_date_entry, self.end_date_entry,
                      self.batch_filter_entry, self.color_filter_entry):
            entry.bind("<Return>", lambda _event: self._invoke(self.on_history_search))
        self.window.minsize(1120, 820)
        center_window(self.window, 1280, 860)
        set_window_icon(self.window)

    def _configure_layout(self) -> None:
        # main_root 由 Toplevel 的 grid 管理，必须给 Toplevel 的行列权重，否则窗口放大后内容不跟随
        self.window.columnconfigure(0, weight=1)
        self.window.rowconfigure(0, weight=1)
        self.main_root.columnconfigure(0, weight=1)
        self.main_root.rowconfigure(1, weight=1)
        self.header_frame.columnconfigure(0, weight=1)
        self.detection_tab.columnconfigure(0, weight=1)
        self.detection_tab.rowconfigure(1, weight=1)
        self.detection_content.columnconfigure(0, weight=3)
        self.detection_content.columnconfigure(1, weight=2)
        self.detection_content.rowconfigure(0, weight=1)
        self.history_tab.columnconfigure(0, weight=1)
        self.history_tab.rowconfigure(1, weight=1)
        self.history_tree_frame.columnconfigure(0, weight=1)
        self.history_tree_frame.rowconfigure(0, weight=1)
        self.control_card.columnconfigure(0, weight=1)
        self.history_filter_card.columnconfigure(5, weight=1)

    # ---- 窗口生命周期 ----
    def present(self) -> None:
        self.window.deiconify()
        self.window.lift()
        self.batch_entry.focus_set()

    def destroy(self) -> None:
        try:
            self.window.destroy()
        except tk.TclError:
            pass

    # ---- Controller 注入的展示方法 ----
    def set_user(self, username: str, role_label: str) -> None:
        self.user_label.configure(text=f"当前用户：{username}（{role_label}）")

    def set_runtime_summary(self, text: str) -> None:
        self.runtime_label.configure(text=text)

    def set_status(self, text: str) -> None:
        self.status_label.configure(text=text)

    def set_batch_no(self, value: str) -> None:
        self.batch_var.set(value)

    def get_batch_no(self) -> str:
        return self.batch_var.get().strip()

    def set_recipe_names(self, names: list[str], selected: str | None = None) -> None:
        choices = ["不使用配方", *names]
        self.recipe_combo.configure(values=choices, state="readonly")
        current = self.recipe_var.get()
        if selected is not None and selected in choices:
            self.recipe_var.set(selected)
        elif current not in choices:
            self.recipe_var.set("不使用配方")

    def get_selected_recipe_name(self) -> str:
        return self.recipe_var.get().strip()

    def focus_batch(self) -> None:
        self.batch_entry.focus_set()

    def set_busy(self, busy: bool) -> None:
        self.start_button.configure(state="disabled" if busy else "normal")
        self.batch_entry.configure(state="disabled" if busy else "normal")
        for button in (
            self.recipes_button,
            self.settings_button,
            self.users_button,
            self.change_password_button,
            self.logout_button,
        ):
            button.configure(state="disabled" if busy else "normal")
        self.recipe_combo.configure(state="disabled" if busy else "readonly")
        self.stop_button.configure(state="normal" if busy else "disabled")

    def set_stop_enabled(self, enabled: bool) -> None:
        self.stop_button.configure(state="normal" if enabled else "disabled")

    def set_stage(self, text: str, level: str = "idle") -> None:
        style = STAGE_STYLES.get(level, STAGE_STYLES["idle"])
        self.stage_label.configure(text=f"当前阶段：{text}", style=style)

    def set_results(
        self, height: str, color: str, status: str, judgement: str = "未判定"
    ) -> None:
        self.height_value_label.configure(text=height)
        self.color_value_label.configure(text=color)
        self.status_value_label.configure(text=status)
        if status == "正常":
            self.status_value_label.configure(style="StatusNormal.TLabel")
        elif status == "异常":
            self.status_value_label.configure(style="StatusAbnormal.TLabel")
        else:
            self.status_value_label.configure(style="StatusValue.TLabel")
        self.judgement_value_label.configure(text=judgement)
        if judgement == "合格":
            self.judgement_value_label.configure(style="StatusNormal.TLabel")
        elif judgement == "不合格":
            self.judgement_value_label.configure(style="StatusAbnormal.TLabel")
        else:
            self.judgement_value_label.configure(style="StatusValue.TLabel")

    def set_preview(self, jpeg_bytes: bytes | None) -> None:
        self._preview_bytes = jpeg_bytes
        if not jpeg_bytes:
            self._preview_photo = None
            self.preview_label.configure(image="", text=PREVIEW_PLACEHOLDER)
            return
        try:
            with Image.open(io.BytesIO(jpeg_bytes)) as image:
                rgb = image.convert("RGB")
                width = self.preview_label.winfo_width()
                height = self.preview_label.winfo_height()
                if width <= 50 or height <= 50:
                    width, height = 680, 380
                max_size = (max(width - 16, 200), max(height - 16, 140))
                rgb.thumbnail(max_size, Image.Resampling.LANCZOS)
                photo = ImageTk.PhotoImage(rgb, master=self.window)
        except Exception as exc:  # noqa: BLE001 - 预览失败不应中断检测
            log.warning("图像预览失败：%s", exc)
            self._preview_photo = None
            self.preview_label.configure(image="", text="图像预览失败")
            return
        self._preview_photo = photo  # 必须保持引用，否则图片空白
        self.preview_label.configure(image=photo, text="")

    def refresh_preview(self) -> None:
        """窗口大小变化后可按当前尺寸重新渲染最近一次图像。"""
        self.set_preview(self._preview_bytes)

    # ---- 表格展示 ----
    def _fill_tree(self, tree, rows: list[dict[str, Any]]) -> None:
        tree.delete(*tree.get_children())
        for index, row in enumerate(rows):
            tags = ["odd" if index % 2 else "even"]
            if (
                str(row.get("status", "")) == "异常"
                or str(row.get("judgement", "")) == "不合格"
            ):
                tags.append("abnormal")
            tree.insert(
                "",
                "end",
                iid=str(row["id"]),
                values=(
                    row.get("detected_at", ""),
                    row.get("batch_no", ""),
                    row.get("height", ""),
                    row.get("color", ""),
                    row.get("status", ""),
                    row.get("recipe_name", "—"),
                    row.get("judgement", "未判定"),
                    row.get("note", ""),
                ),
                tags=tuple(tags),
            )

    def set_latest_rows(self, rows: list[dict[str, Any]]) -> None:
        self._fill_tree(self.latest_tree, rows)
        if rows:
            self.latest_empty_label.place_forget()
        else:
            self.latest_empty_label.place(relx=0.5, rely=0.55, anchor="center")

    def set_history_rows(self, rows: list[dict[str, Any]]) -> None:
        self._fill_tree(self.history_tree, rows)
        if rows:
            self.history_empty_label.place_forget()
        else:
            self.history_empty_label.place(relx=0.5, rely=0.55, anchor="center")

    def set_history_pagination(self, page: int, total_pages: int, total: int) -> None:
        self.history_page_label.configure(
            text=f"第 {page} / {total_pages} 页 · 共 {total} 条"
        )
        self.history_total_label.configure(text=f"共 {total} 条记录")
        self.history_prev_button.configure(state="normal" if page > 1 else "disabled")
        self.history_next_button.configure(
            state="normal" if page < total_pages else "disabled"
        )

    # ---- 历史筛选值 ----
    def get_history_filters(self) -> dict[str, str]:
        return {
            "start_date": self.start_date_var.get().strip(),
            "end_date": self.end_date_var.get().strip(),
            "batch": self.batch_filter_var.get().strip(),
            "color": self.color_filter_var.get().strip(),
            "status": self.status_filter_var.get().strip(),
        }

    def reset_history_filters(self) -> None:
        self.start_date_var.set("")
        self.end_date_var.set("")
        self.batch_filter_var.set("")
        self.color_filter_var.set("")
        self.status_filter_var.set("全部")

    # ---- .ui 回调：只做薄转发 ----
    @staticmethod
    def _invoke(hook, *args):
        if callable(hook):
            return hook(*args)
        return None

    def _on_tab_changed(self, _event=None) -> None:
        try:
            if self.notebook.index("current") == 1:
                self._invoke(self.on_history_tab)
        except tk.TclError:
            pass

    def on_start_click(self) -> None:
        self._invoke(self.on_start)

    def on_stop_click(self) -> None:
        self._invoke(self.on_stop)

    def on_settings_click(self) -> None:
        self._invoke(self.on_settings)

    def on_users_click(self) -> None:
        self._invoke(self.on_users)

    def on_recipes_click(self) -> None:
        self._invoke(self.on_recipes)

    def on_change_password_click(self) -> None:
        self._invoke(self.on_change_password)

    def on_logout_click(self) -> None:
        self._invoke(self.on_logout)

    def on_history_search_click(self) -> None:
        self._invoke(self.on_history_search)

    def on_history_reset_click(self) -> None:
        self._invoke(self.on_history_reset)

    def on_history_export_click(self) -> None:
        self._invoke(self.on_history_export)

    def on_history_prev_click(self) -> None:
        self._invoke(self.on_history_prev)

    def on_history_next_click(self) -> None:
        self._invoke(self.on_history_next)
