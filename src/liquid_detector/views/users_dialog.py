# -*- coding: utf-8 -*-
"""账号管理对话框：界面来自 users.ui。"""
from __future__ import annotations

import tkinter as tk
from typing import Any

from ..common.ui import center_on_parent, set_window_icon
from .common import build_ui

ROLE_LABELS = {"admin": "管理员", "operator": "操作员"}
ROLE_CODES = {label: code for code, label in ROLE_LABELS.items()}


class UsersDialog:
    def __init__(self, parent: tk.Misc, users: list[dict[str, Any]], modal: bool = True):
        self.parent = parent
        self.modal = modal
        self.on_add_user = None
        self.on_reset_selected = None
        self.on_delete_selected = None
        self.builder = build_ui("users.ui")
        self.window: tk.Toplevel = self.builder.get_object("userswindow", parent)
        self.builder.connect_callbacks(self)
        self.window.withdraw()

        self.users_tree = self.builder.get_object("users_tree", parent)
        self.users_vscroll = self.builder.get_object("users_vscroll", parent)
        self.new_username_entry = self.builder.get_object("new_username_entry", parent)
        self.new_password_entry = self.builder.get_object("new_password_entry", parent)
        self.new_role_combo = self.builder.get_object("new_role_combo", parent)
        self.error_label = self.builder.get_object("users_error_label", parent)

        self.username_var = tk.StringVar(master=self.window, value="")
        self.password_var = tk.StringVar(master=self.window, value="")
        self.role_var = tk.StringVar(master=self.window, value="操作员")
        self.new_username_entry.configure(textvariable=self.username_var)
        self.new_password_entry.configure(textvariable=self.password_var)
        self.new_role_combo.configure(
            values=("操作员", "管理员"),
            textvariable=self.role_var,
            state="readonly",
        )
        self.users_tree.configure(yscrollcommand=self.users_vscroll.set)
        self.users_vscroll.configure(command=self.users_tree.yview)
        self.users_tree.tag_configure("odd", background="#f8fafc")
        self.users_tree.tag_configure("even", background="#ffffff")
        card = self.builder.get_object("users_card", parent)
        card.columnconfigure(0, weight=1)
        card.rowconfigure(2, weight=1)
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        set_window_icon(self.window)
        self.set_users(users)

    def set_users(self, users: list[dict[str, Any]]) -> None:
        self.users_tree.delete(*self.users_tree.get_children())
        for index, user in enumerate(users):
            tag = "odd" if index % 2 else "even"
            self.users_tree.insert(
                "",
                "end",
                iid=str(user["id"]),
                values=(
                    user.get("username", ""),
                    ROLE_LABELS.get(user.get("role", ""), user.get("role", "")),
                    user.get("created_at", ""),
                ),
                tags=(tag,),
            )

    def get_new_account(self) -> tuple[str, str, str]:
        role = ROLE_CODES.get(self.role_var.get(), "operator")
        return self.username_var.get().strip(), self.password_var.get(), role

    def get_password_input(self) -> str:
        return self.password_var.get()

    def get_selected_user_id(self) -> int | None:
        selected = self.users_tree.selection()
        if not selected:
            return None
        try:
            return int(selected[0])
        except (TypeError, ValueError):
            return None

    def show_error(self, message: str) -> None:
        self.error_label.configure(text=message or "")

    def clear_add_form(self) -> None:
        self.username_var.set("")
        self.password_var.set("")
        self.show_error("")

    def clear_password_field(self) -> None:
        self.password_var.set("")

    def present(self) -> None:
        self.window.transient(self.parent)
        center_on_parent(self.window, self.parent, 860, 640)
        self.window.deiconify()
        self.window.lift()
        if self.modal:
            try:
                self.window.wait_visibility()
                self.window.grab_set()
            except tk.TclError:
                pass
        self.new_username_entry.focus_set()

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

    def on_add_user_click(self) -> None:
        self._invoke(self.on_add_user)

    def on_reset_selected_click(self) -> None:
        self._invoke(self.on_reset_selected)

    def on_delete_selected_click(self) -> None:
        self._invoke(self.on_delete_selected)

    def on_close_click(self) -> None:
        self.close()
