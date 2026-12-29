# -*- coding: utf-8 -*-
"""登录窗口：界面来自 login.ui，运行期由 pygubu.Builder 加载。"""
from __future__ import annotations

import tkinter as tk

from ..common.config import APP_VERSION
from ..common.ui import center_window, set_window_icon
from .common import build_ui


class LoginView:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.on_login = None
        self.on_exit = None
        self.builder = build_ui("login.ui")
        self.window: tk.Toplevel = self.builder.get_object("loginwindow", root)
        self.builder.connect_callbacks(self)
        self.window.withdraw()

        self.username_entry = self.builder.get_object("login_username_entry", root)
        self.password_entry = self.builder.get_object("login_password_entry", root)
        self.login_button = self.builder.get_object("login_button", root)
        self.exit_button = self.builder.get_object("login_exit_button", root)
        self.error_label = self.builder.get_object("login_error_label", root)
        self.version_label = self.builder.get_object("login_version_label", root)

        self.username_var = tk.StringVar(master=self.window, value="")
        self.password_var = tk.StringVar(master=self.window, value="")
        self.username_entry.configure(textvariable=self.username_var)
        self.password_entry.configure(textvariable=self.password_var)
        self.version_label.configure(text=f"版本 {APP_VERSION}")

        self.window.bind("<Return>", self._on_return)
        self.window.bind("<Escape>", lambda _event: self._invoke(self.on_exit))
        self.window.protocol("WM_DELETE_WINDOW", lambda: self._invoke(self.on_exit))
        center_window(self.window, 580, 500)
        set_window_icon(self.window)

    # ---- 提供给 Controller 的接口 ----
    def present(self) -> None:
        self.window.deiconify()
        self.window.lift()
        self.username_entry.focus_set()

    def get_credentials(self) -> tuple[str, str]:
        return self.username_var.get().strip(), self.password_var.get()

    def show_error(self, message: str) -> None:
        self.error_label.configure(text=message or "")

    def clear_error(self) -> None:
        self.error_label.configure(text="")

    def clear_password(self) -> None:
        self.password_var.set("")

    def reset_form(self) -> None:
        self.password_var.set("")
        self.show_error("")

    def close(self) -> None:
        try:
            self.window.destroy()
        except tk.TclError:
            pass

    # ---- .ui 中的回调统一转发 ----
    def _invoke(self, hook):
        if callable(hook):
            return hook()
        return None

    def _on_return(self, _event=None):
        self._invoke(self.on_login)
        return "break"

    def on_login_click(self) -> None:
        self._invoke(self.on_login)

    def on_exit_click(self) -> None:
        self._invoke(self.on_exit)
