# -*- coding: utf-8 -*-
"""修改密码对话框：界面来自 password.ui。"""
from __future__ import annotations

import tkinter as tk

from ..common.ui import center_on_parent, set_window_icon
from .common import build_ui


class PasswordDialog:
    def __init__(self, parent: tk.Misc, modal: bool = True):
        self.parent = parent
        self.modal = modal
        self.on_save = None
        self.builder = build_ui("password.ui")
        self.window: tk.Toplevel = self.builder.get_object("passwordwindow", parent)
        self.builder.connect_callbacks(self)
        self.window.withdraw()

        self.current_entry = self.builder.get_object("current_password_entry", parent)
        self.new_entry = self.builder.get_object("new_password_entry", parent)
        self.confirm_entry = self.builder.get_object("confirm_password_entry", parent)
        self.error_label = self.builder.get_object("password_error_label", parent)

        self.current_var = tk.StringVar(master=self.window, value="")
        self.new_var = tk.StringVar(master=self.window, value="")
        self.confirm_var = tk.StringVar(master=self.window, value="")
        self.current_entry.configure(textvariable=self.current_var)
        self.new_entry.configure(textvariable=self.new_var)
        self.confirm_entry.configure(textvariable=self.confirm_var)
        card = self.builder.get_object("password_card", parent)
        card.columnconfigure(1, weight=1)
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        set_window_icon(self.window)
        self.window.bind("<Return>", lambda _event: self.on_save_click())
        self.window.bind("<Escape>", lambda _event: self.on_cancel_click())

    def get_values(self) -> tuple[str, str, str]:
        return self.current_var.get(), self.new_var.get(), self.confirm_var.get()

    def show_error(self, message: str) -> None:
        self.error_label.configure(text=message or "")

    def clear_fields(self) -> None:
        self.current_var.set("")
        self.new_var.set("")
        self.confirm_var.set("")
        self.show_error("")

    def present(self) -> None:
        self.window.transient(self.parent)
        center_on_parent(self.window, self.parent, 500, 430)
        self.window.deiconify()
        self.window.lift()
        if self.modal:
            try:
                self.window.wait_visibility()
                self.window.grab_set()
            except tk.TclError:
                pass
        self.current_entry.focus_set()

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
