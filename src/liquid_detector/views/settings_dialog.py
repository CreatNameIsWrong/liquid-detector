# -*- coding: utf-8 -*-
"""设置对话框：界面来自 settings.ui。"""
from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog

from ..common.ui import center_on_parent, set_window_icon
from .common import build_ui

SOURCE_OPTIONS = (("mock_camera", "模拟工业相机"), ("folder", "本地文件夹"))
ALGORITHM_OPTIONS = (("mock", "内置模拟服务"), ("remote", "远程 HTTP 服务"))


class SettingsDialog:
    def __init__(self, parent: tk.Misc, settings: dict, modal: bool = True):
        self.parent = parent
        self.modal = modal
        self.on_save = None
        self.builder = build_ui("settings.ui")
        self.window: tk.Toplevel = self.builder.get_object("settingswindow", parent)
        self.builder.connect_callbacks(self)
        self.window.withdraw()

        self.source_combo = self.builder.get_object("source_combo", parent)
        self.folder_entry = self.builder.get_object("folder_entry", parent)
        self.browse_button = self.builder.get_object("browse_button", parent)
        self.algorithm_combo = self.builder.get_object("algorithm_combo", parent)
        self.service_url_entry = self.builder.get_object("service_url_entry", parent)
        self.api_key_entry = self.builder.get_object("api_key_entry", parent)
        self.error_label = self.builder.get_object("settings_error_label", parent)

        self._source_to_label = dict(SOURCE_OPTIONS)
        self._source_label_to_code = {label: code for code, label in SOURCE_OPTIONS}
        self._algorithm_to_label = dict(ALGORITHM_OPTIONS)
        self._algorithm_label_to_code = {
            label: code for code, label in ALGORITHM_OPTIONS
        }

        self.source_var = tk.StringVar(master=self.window, value="")
        self.folder_var = tk.StringVar(master=self.window, value="")
        self.algorithm_var = tk.StringVar(master=self.window, value="")
        self.service_url_var = tk.StringVar(master=self.window, value="")
        self.api_key_var = tk.StringVar(master=self.window, value="")

        self.source_combo.configure(
            values=[label for _, label in SOURCE_OPTIONS],
            textvariable=self.source_var,
            state="readonly",
        )
        self.algorithm_combo.configure(
            values=[label for _, label in ALGORITHM_OPTIONS],
            textvariable=self.algorithm_var,
            state="readonly",
        )
        self.folder_entry.configure(textvariable=self.folder_var)
        self.service_url_entry.configure(textvariable=self.service_url_var)
        self.api_key_entry.configure(textvariable=self.api_key_var)

        self.source_combo.bind("<<ComboboxSelected>>", self._on_mode_changed)
        self.algorithm_combo.bind("<<ComboboxSelected>>", self._on_mode_changed)
        card = self.builder.get_object("settings_card", parent)
        card.columnconfigure(1, weight=1)
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        set_window_icon(self.window)
        self.set_settings(settings)

    def set_settings(self, settings: dict) -> None:
        source = str(settings.get("source_type", "mock_camera"))
        algorithm = str(settings.get("algorithm_mode", "mock"))
        self.source_var.set(self._source_to_label.get(source, "模拟工业相机"))
        self.algorithm_var.set(self._algorithm_to_label.get(algorithm, "内置模拟服务"))
        self.folder_var.set(str(settings.get("folder_path", "")))
        self.service_url_var.set(str(settings.get("service_url", "")))
        self.api_key_var.set(str(settings.get("api_key", "")))
        self._sync_state()

    def get_settings(self) -> dict[str, str]:
        return {
            "source_type": self._source_label_to_code.get(
                self.source_var.get(), "mock_camera"
            ),
            "folder_path": self.folder_var.get().strip(),
            "algorithm_mode": self._algorithm_label_to_code.get(
                self.algorithm_var.get(), "mock"
            ),
            "service_url": self.service_url_var.get().strip(),
            "api_key": self.api_key_var.get().strip(),
        }

    def show_error(self, message: str) -> None:
        self.error_label.configure(text=message or "")

    def _on_mode_changed(self, _event=None) -> None:
        self._sync_state()

    def _sync_state(self) -> None:
        folder_mode = self._source_label_to_code.get(self.source_var.get()) == "folder"
        self.folder_entry.configure(state="normal" if folder_mode else "disabled")
        self.browse_button.configure(state="normal" if folder_mode else "disabled")
        remote_mode = (
            self._algorithm_label_to_code.get(self.algorithm_var.get()) == "remote"
        )
        self.service_url_entry.configure(state="normal" if remote_mode else "disabled")
        self.api_key_entry.configure(state="normal" if remote_mode else "disabled")

    def present(self) -> None:
        self.window.transient(self.parent)
        center_on_parent(self.window, self.parent, 700, 700)
        self.window.deiconify()
        self.window.lift()
        if self.modal:
            try:
                self.window.wait_visibility()
                self.window.grab_set()
            except tk.TclError:
                pass
        self.source_combo.focus_set()

    def close(self) -> None:
        try:
            self.window.grab_release()
        except tk.TclError:
            pass
        try:
            self.window.destroy()
        except tk.TclError:
            pass

    def _invoke(self, hook):
        if callable(hook):
            return hook()
        return None

    def on_save_click(self) -> None:
        self._invoke(self.on_save)

    def on_cancel_click(self) -> None:
        self.close()

    def on_browse_click(self) -> None:
        current = self.folder_var.get().strip()
        initial = current if current and Path(current).is_dir() else str(Path.home())
        chosen = filedialog.askdirectory(
            parent=self.window,
            initialdir=initial,
            title="选择本地图片文件夹",
            mustexist=True,
        )
        if chosen:
            self.folder_var.set(chosen)
            self.show_error("")
