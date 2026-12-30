# -*- coding: utf-8 -*-
"""配方管理对话框：界面来自 recipes.ui。"""
from __future__ import annotations

import re
import tkinter as tk
from typing import Any

from ..common.ui import center_on_parent, set_window_icon
from .common import build_ui

_COLOR_SPLIT_RE = re.compile(r"[\n\r,，、;；]+")


def _fmt_number(value: Any) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    return f"{number:g}"


class RecipeDialog:
    def __init__(self, parent: tk.Misc, recipes: list[dict[str, Any]], modal: bool = True):
        self.parent = parent
        self.modal = modal
        self.on_add = None
        self.on_save = None
        self.on_delete = None
        self._recipes_by_id: dict[int, dict[str, Any]] = {}
        self._filling = False

        self.builder = build_ui("recipes.ui")
        self.window: tk.Toplevel = self.builder.get_object("recipeswindow", parent)
        self.builder.connect_callbacks(self)
        self.window.withdraw()

        self.recipes_tree = self.builder.get_object("recipes_tree", parent)
        self.recipes_vscroll = self.builder.get_object("recipes_vscroll", parent)
        self.name_entry = self.builder.get_object("recipe_name_entry", parent)
        self.qualified_text = self.builder.get_object("qualified_colors_text", parent)
        self.unqualified_text = self.builder.get_object("unqualified_colors_text", parent)
        self.target_entry = self.builder.get_object("target_height_entry", parent)
        self.tolerance_entry = self.builder.get_object("height_tolerance_entry", parent)
        self.range_label = self.builder.get_object("height_range_label", parent)
        self.error_label = self.builder.get_object("recipes_error_label", parent)

        self.name_var = tk.StringVar(master=self.window, value="")
        self.target_var = tk.StringVar(master=self.window, value="")
        self.tolerance_var = tk.StringVar(master=self.window, value="")
        self.name_entry.configure(textvariable=self.name_var)
        self.target_entry.configure(textvariable=self.target_var)
        self.tolerance_entry.configure(textvariable=self.tolerance_var)
        self.recipes_tree.configure(yscrollcommand=self.recipes_vscroll.set)
        self.recipes_vscroll.configure(command=self.recipes_tree.yview)
        self.recipes_tree.tag_configure("odd", background="#f8fafc")
        self.recipes_tree.tag_configure("even", background="#ffffff")
        self.recipes_tree.bind("<<TreeviewSelect>>", self._on_tree_select)

        card = self.builder.get_object("recipes_card", parent)
        card.columnconfigure(0, weight=1)
        card.rowconfigure(2, weight=1)
        form = self.builder.get_object("recipes_form", parent)
        form.columnconfigure(1, weight=1)
        form.columnconfigure(3, weight=1)

        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.window.bind("<Escape>", lambda _event: self.close())
        set_window_icon(self.window)
        self.set_recipes(recipes)

    # ------------------------------------------------------------------ 数据展示
    def set_recipes(self, recipes: list[dict[str, Any]], select_id: int | None = None) -> None:
        self._recipes_by_id = {int(r["id"]): r for r in recipes}
        self._filling = True
        try:
            self.recipes_tree.delete(*self.recipes_tree.get_children())
            for index, recipe in enumerate(recipes):
                tag = "odd" if index % 2 else "even"
                good = "、".join(recipe.get("qualified_colors", [])) or "—"
                bad = "、".join(recipe.get("unqualified_colors", [])) or "—"
                self.recipes_tree.insert(
                    "",
                    "end",
                    iid=str(recipe["id"]),
                    values=(
                        recipe.get("name", ""),
                        good,
                        bad,
                        _fmt_number(recipe.get("target_height", "")),
                        f"±{_fmt_number(recipe.get('height_tolerance', ''))}",
                    ),
                    tags=(tag,),
                )
        finally:
            self._filling = False
        if select_id is not None and self.recipes_tree.exists(str(select_id)):
            self.recipes_tree.selection_set(str(select_id))
            self.recipes_tree.focus(str(select_id))
            self.recipes_tree.see(str(select_id))
            self._on_tree_select()
        elif not recipes:
            self.clear_form()

    def select_recipe(self, recipe_id: int) -> None:
        if self.recipes_tree.exists(str(recipe_id)):
            self.recipes_tree.selection_set(str(recipe_id))
            self.recipes_tree.focus(str(recipe_id))
            self.recipes_tree.see(str(recipe_id))
            self._on_tree_select()

    def _on_tree_select(self, _event=None) -> None:
        if self._filling:
            return
        selection = self.recipes_tree.selection()
        if not selection:
            return
        try:
            recipe_id = int(selection[0])
        except (TypeError, ValueError):
            return
        recipe = self._recipes_by_id.get(recipe_id)
        if recipe is None:
            return
        self._fill_form(recipe)

    def _fill_form(self, recipe: dict[str, Any]) -> None:
        self._filling = True
        try:
            self.name_var.set(str(recipe.get("name", "")))
            self.qualified_text.delete("1.0", "end")
            self.qualified_text.insert("1.0", "\n".join(recipe.get("qualified_colors", [])))
            self.unqualified_text.delete("1.0", "end")
            self.unqualified_text.insert("1.0", "\n".join(recipe.get("unqualified_colors", [])))
            self.target_var.set(_fmt_number(recipe.get("target_height", "")))
            self.tolerance_var.set(_fmt_number(recipe.get("height_tolerance", "")))
            lower = recipe.get("lower_limit")
            upper = recipe.get("upper_limit")
            if lower is not None and upper is not None:
                self.range_label.configure(
                    text=f"合格高度范围：{_fmt_number(lower)} ~ {_fmt_number(upper)}"
                )
            self.show_error("")
        finally:
            self._filling = False

    def get_selected_id(self) -> int | None:
        selection = self.recipes_tree.selection()
        if not selection:
            return None
        try:
            return int(selection[0])
        except (TypeError, ValueError):
            return None

    # ------------------------------------------------------------------ 表单
    @staticmethod
    def _parse_colors(text: str) -> list[str]:
        return [item.strip() for item in _COLOR_SPLIT_RE.split(text) if item.strip()]

    def get_form(self) -> dict[str, Any]:
        return {
            "name": self.name_var.get().strip(),
            "qualified_colors": self._parse_colors(self.qualified_text.get("1.0", "end-1c")),
            "unqualified_colors": self._parse_colors(self.unqualified_text.get("1.0", "end-1c")),
            "target_height": self.target_var.get().strip(),
            "height_tolerance": self.tolerance_var.get().strip(),
        }

    def clear_form(self) -> None:
        self._filling = True
        try:
            self.name_var.set("")
            self.target_var.set("")
            self.tolerance_var.set("")
            self.qualified_text.delete("1.0", "end")
            self.unqualified_text.delete("1.0", "end")
            self.range_label.configure(
                text="合格高度范围：目标高度 ± 高度公差（例如目标 20、公差 1 → 19 ~ 21）"
            )
            selection = self.recipes_tree.selection()
            if selection:
                self.recipes_tree.selection_remove(*selection)
            self.show_error("")
        finally:
            self._filling = False

    def show_error(self, message: str) -> None:
        self.error_label.configure(text=message or "")

    # ------------------------------------------------------------------ 模态与回调
    def present(self) -> None:
        self.window.transient(self.parent)
        center_on_parent(self.window, self.parent, 980, 760)
        self.window.deiconify()
        self.window.lift()
        if self.modal:
            try:
                self.window.wait_visibility()
                self.window.grab_set()
            except tk.TclError:
                pass
        self.name_entry.focus_set()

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

    def on_add_click(self) -> None:
        self._invoke(self.on_add)

    def on_save_click(self) -> None:
        self._invoke(self.on_save)

    def on_delete_click(self) -> None:
        self._invoke(self.on_delete)

    def on_clear_click(self) -> None:
        self.clear_form()

    def on_close_click(self) -> None:
        self.close()
