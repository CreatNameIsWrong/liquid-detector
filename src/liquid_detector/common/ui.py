# -*- coding: utf-8 -*-
"""UI 基础设施：DPI、字体、ttk 主题、窗口居中工具。

颜色、字体、间距统一由 THEME 管理；业务界面只引用样式名。
"""
from __future__ import annotations

import ctypes
import sys
import tkinter as tk
from ctypes import wintypes
from tkinter import font as tkfont
from tkinter import ttk

FONT_FAMILY = "Microsoft YaHei UI"

THEME = {
    "primary": "#2563eb",
    "primary_hover": "#1d4ed8",
    "primary_pressed": "#1e40af",
    "primary_light": "#eff6ff",
    "primary_disabled": "#93c5fd",
    "success": "#15803d",
    "success_light": "#ecfdf5",
    "warning": "#b45309",
    "danger": "#dc2626",
    "danger_hover": "#b91c1c",
    "danger_light": "#fef2f2",
    "danger_disabled": "#fca5a5",
    "bg_app": "#f1f5f9",
    "bg_card": "#ffffff",
    "bg_header": "#142c4c",
    "bg_header_hover": "#23456f",
    "bg_soft": "#f8fafc",
    "bg_preview": "#0f172a",
    "text_primary": "#0f172a",
    "text_second": "#334155",
    "text_muted": "#64748b",
    "text_header_muted": "#cbd5e1",
    "preview_muted": "#94a3b8",
    "border": "#cbd5e1",
    "border_light": "#e2e8f0",
    "stripe": "#f8fafc",
    "status_bg": "#e2e8f0",
}


def setup_dpi(app_id: str) -> None:
    """设置 AppUserModelID 与 Per-Monitor DPI 感知，必须在 Tk() 之前调用。"""
    if sys.platform != "win32":
        return
    try:
        shell32 = ctypes.WinDLL("shell32")
        shell32.SetCurrentProcessExplicitAppUserModelID.argtypes = [wintypes.LPCWSTR]
        shell32.SetCurrentProcessExplicitAppUserModelID.restype = ctypes.c_long
        shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    except Exception:
        pass
    try:
        shcore = ctypes.WinDLL("shcore")
        shcore.SetProcessDpiAwareness.argtypes = [ctypes.c_int]
        shcore.SetProcessDpiAwareness.restype = ctypes.c_int
        shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            user32 = ctypes.WinDLL("user32")
            user32.SetProcessDPIAware.argtypes = []
            user32.SetProcessDPIAware.restype = wintypes.BOOL
            user32.SetProcessDPIAware()
        except Exception:
            pass


def setup_fonts(family: str = FONT_FAMILY, size: int = 10) -> None:
    """统一命名字体。必须在创建控件前设置。"""
    names = (
        "TkDefaultFont",
        "TkTextFont",
        "TkHeadingFont",
        "TkMenuFont",
        "TkSmallCaptionFont",
        "TkIconFont",
        "TkTooltipFont",
    )
    for name in names:
        try:
            tkfont.nametofont(name).configure(family=family, size=size)
        except tk.TclError:
            pass


def setup_treeview_rowheight(style: ttk.Style, root: tk.Misc) -> int:
    """按实际字体行高设置 Treeview 行高，禁止使用默认 20px。"""
    base = tkfont.Font(root=root, family=FONT_FAMILY, size=10)
    linespace = int(base.metrics("linespace"))
    try:
        scaling = float(root.tk.call("tk", "scaling"))
    except Exception:
        scaling = 1.333
    reserve = max(8, int(round(8 * scaling / 1.333)))
    rowheight = linespace + reserve
    style.configure("Treeview", rowheight=rowheight)
    return rowheight


def setup_style(root: tk.Misc | None = None) -> ttk.Style:
    """配置 clam 主题与命名样式；返回 Style 对象。"""
    t = THEME
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    base_font = (FONT_FAMILY, 10)
    style.configure(".", font=base_font, background=t["bg_card"], foreground=t["text_primary"])
    style.configure("TFrame", background=t["bg_card"])
    style.configure("App.TFrame", background=t["bg_app"])
    style.configure("Card.TFrame", background=t["bg_card"], relief="solid", borderwidth=1)
    style.configure("Header.TFrame", background=t["bg_header"])
    style.configure("Preview.TFrame", background=t["bg_preview"])

    # ---- Label 样式（ttk Label 不继承父容器背景，按使用场景显式指定）----
    style.configure("TLabel", background=t["bg_card"], foreground=t["text_primary"], font=base_font)
    style.configure("Card.TLabel", background=t["bg_card"], foreground=t["text_primary"], font=base_font)
    style.configure("App.TLabel", background=t["bg_app"], foreground=t["text_primary"], font=base_font)
    style.configure("Header.TLabel", background=t["bg_header"], foreground="#ffffff", font=base_font)
    style.configure(
        "HeaderTitle.TLabel",
        background=t["bg_header"],
        foreground="#ffffff",
        font=(FONT_FAMILY, 18, "bold"),
    )
    style.configure(
        "HeaderSubtitle.TLabel",
        background=t["bg_header"],
        foreground=t["text_header_muted"],
        font=(FONT_FAMILY, 9),
    )
    style.configure(
        "Title.TLabel",
        background=t["bg_card"],
        foreground=t["primary"],
        font=(FONT_FAMILY, 22, "bold"),
    )
    style.configure(
        "Subtitle.TLabel",
        background=t["bg_card"],
        foreground=t["text_muted"],
        font=(FONT_FAMILY, 10),
    )
    style.configure(
        "SectionTitle.TLabel",
        background=t["bg_card"],
        foreground=t["text_primary"],
        font=(FONT_FAMILY, 12, "bold"),
    )
    style.configure(
        "DialogTitle.TLabel",
        background=t["bg_card"],
        foreground=t["primary"],
        font=(FONT_FAMILY, 15, "bold"),
    )
    style.configure(
        "FieldLabel.TLabel",
        background=t["bg_card"],
        foreground=t["text_second"],
        font=(FONT_FAMILY, 10),
    )
    style.configure(
        "Muted.TLabel",
        background=t["bg_card"],
        foreground=t["text_muted"],
        font=(FONT_FAMILY, 9),
    )
    style.configure(
        "Hint.TLabel",
        background=t["bg_card"],
        foreground=t["text_muted"],
        font=(FONT_FAMILY, 9),
    )
    style.configure(
        "Error.TLabel",
        background=t["bg_card"],
        foreground=t["danger"],
        font=(FONT_FAMILY, 9),
    )
    style.configure(
        "ResultKey.TLabel",
        background=t["bg_card"],
        foreground=t["text_muted"],
        font=(FONT_FAMILY, 11),
    )
    style.configure(
        "ResultValue.TLabel",
        background=t["bg_card"],
        foreground=t["text_primary"],
        font=(FONT_FAMILY, 20, "bold"),
    )
    style.configure(
        "StatusValue.TLabel",
        background=t["bg_card"],
        foreground=t["text_muted"],
        font=(FONT_FAMILY, 20, "bold"),
    )
    style.configure(
        "StatusNormal.TLabel",
        background=t["bg_card"],
        foreground=t["success"],
        font=(FONT_FAMILY, 20, "bold"),
    )
    style.configure(
        "StatusAbnormal.TLabel",
        background=t["bg_card"],
        foreground=t["danger"],
        font=(FONT_FAMILY, 20, "bold"),
    )
    style.configure(
        "Preview.TLabel",
        background=t["bg_preview"],
        foreground=t["preview_muted"],
        font=(FONT_FAMILY, 11),
        anchor="center",
        justify="center",
    )
    style.configure(
        "StatusBar.TLabel",
        background=t["status_bg"],
        foreground=t["text_second"],
        font=(FONT_FAMILY, 9),
        padding=(16, 6),
    )
    style.configure(
        "Footer.TLabel",
        background=t["bg_card"],
        foreground=t["text_muted"],
        font=(FONT_FAMILY, 8),
    )

    # 阶段提示条（动态切换样式名）
    for name, bg, fg in (
        ("StageIdle", t["bg_soft"], t["text_second"]),
        ("StageInfo", t["primary_light"], t["primary_hover"]),
        ("StageSuccess", t["success_light"], t["success"]),
        ("StageError", t["danger_light"], t["danger_hover"]),
    ):
        style.configure(
            f"{name}.TLabel",
            background=bg,
            foreground=fg,
            font=(FONT_FAMILY, 10, "bold"),
            padding=(10, 7),
        )

    # ---- 按钮 ----
    style.configure(
        "TButton",
        padding=(12, 6),
        relief="flat",
        background=t["border_light"],
        foreground=t["text_primary"],
        bordercolor=t["border"],
        lightcolor=t["border_light"],
        darkcolor=t["border_light"],
    )
    style.map(
        "TButton",
        background=[
            ("disabled", t["border_light"]),
            ("pressed", t["border"]),
            ("active", t["border"]),
        ],
        foreground=[("disabled", "#94a3b8")],
    )
    style.configure(
        "Accent.TButton",
        padding=(16, 7),
        relief="flat",
        background=t["primary"],
        foreground="#ffffff",
        bordercolor=t["primary"],
        lightcolor=t["primary"],
        darkcolor=t["primary"],
        font=(FONT_FAMILY, 10, "bold"),
    )
    style.map(
        "Accent.TButton",
        background=[
            ("disabled", t["primary_disabled"]),
            ("pressed", t["primary_pressed"]),
            ("active", t["primary_hover"]),
        ],
        foreground=[("disabled", "#ffffff")],
        bordercolor=[("disabled", t["primary_disabled"])],
    )
    style.configure(
        "Danger.TButton",
        padding=(16, 7),
        relief="flat",
        background=t["danger"],
        foreground="#ffffff",
        bordercolor=t["danger"],
        lightcolor=t["danger"],
        darkcolor=t["danger"],
        font=(FONT_FAMILY, 10, "bold"),
    )
    style.map(
        "Danger.TButton",
        background=[
            ("disabled", "#f1f5f9"),
            ("pressed", t["danger_hover"]),
            ("active", t["danger_hover"]),
        ],
        foreground=[("disabled", "#94a3b8")],
        bordercolor=[("disabled", "#f1f5f9")],
    )
    style.configure(
        "HeaderGhost.TButton",
        padding=(10, 5),
        relief="flat",
        background=t["bg_header"],
        foreground="#ffffff",
        bordercolor=t["bg_header"],
        lightcolor=t["bg_header"],
        darkcolor=t["bg_header"],
        font=(FONT_FAMILY, 9),
    )
    style.map(
        "HeaderGhost.TButton",
        background=[
            ("disabled", t["bg_header"]),
            ("pressed", t["bg_header_hover"]),
            ("active", t["bg_header_hover"]),
        ],
        foreground=[("disabled", "#64748b")],
        bordercolor=[
            ("disabled", t["bg_header"]),
            ("active", t["bg_header_hover"]),
        ],
    )

    # ---- 输入框 / 下拉框 ----
    style.configure(
        "TEntry",
        fieldbackground="#ffffff",
        foreground=t["text_primary"],
        bordercolor=t["border"],
        lightcolor=t["border"],
        darkcolor=t["border"],
        padding=6,
    )
    style.map(
        "TEntry",
        bordercolor=[("focus", t["primary"])],
        lightcolor=[("focus", t["primary"])],
        fieldbackground=[("disabled", t["bg_app"])],
    )
    style.configure(
        "TCombobox",
        fieldbackground="#ffffff",
        foreground=t["text_primary"],
        arrowcolor=t["text_muted"],
        arrowsize=14,
        bordercolor=t["border"],
        lightcolor=t["border"],
        darkcolor=t["border"],
        padding=4,
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", "#ffffff"), ("disabled", t["bg_app"])],
        foreground=[("readonly", t["text_primary"])],
        bordercolor=[("focus", t["primary"])],
    )

    # ---- Notebook ----
    style.configure("TNotebook", background=t["bg_app"], borderwidth=0, tabmargins=(8, 8, 8, 0))
    style.configure(
        "TNotebook.Tab",
        padding=(22, 9),
        background="#e2e8f0",
        foreground=t["text_second"],
        font=(FONT_FAMILY, 10),
        bordercolor=t["border_light"],
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", "#ffffff"), ("active", "#edf2f7")],
        foreground=[("selected", t["primary"]), ("active", t["text_primary"])],
        font=[("selected", (FONT_FAMILY, 10, "bold"))],
    )

    # ---- Treeview ----
    style.configure(
        "Treeview",
        background="#ffffff",
        fieldbackground="#ffffff",
        foreground=t["text_primary"],
        bordercolor=t["border_light"],
        lightcolor=t["border_light"],
        darkcolor=t["border_light"],
        font=base_font,
        rowheight=30,
    )
    style.configure(
        "Treeview.Heading",
        background="#e8eef5",
        foreground=t["text_primary"],
        font=(FONT_FAMILY, 10, "bold"),
        relief="flat",
        padding=(6, 6),
    )
    style.map(
        "Treeview",
        background=[("selected", "#dbeafe")],
        foreground=[("selected", t["text_primary"])],
    )
    setup_treeview_rowheight(style, root) if root is not None else None

    # 滚动条 / 分隔线微调
    style.configure(
        "Vertical.TScrollbar",
        troughcolor="#f1f5f9",
        background="#cbd5e1",
        bordercolor="#e2e8f0",
        arrowcolor="#64748b",
        width=12,
    )
    style.configure(
        "Horizontal.TScrollbar",
        troughcolor="#f1f5f9",
        background="#cbd5e1",
        bordercolor="#e2e8f0",
        arrowcolor="#64748b",
    )
    style.configure("TSeparator", background=t["border_light"])
    return style


def center_window(window: tk.Misc, width: int, height: int) -> None:
    """在屏幕中央放置窗口并设置尺寸。"""
    try:
        window.update_idletasks()
        sw = window.winfo_screenwidth()
        sh = window.winfo_screenheight()
    except tk.TclError:
        return
    x = max((sw - width) // 2, 0)
    y = max((sh - height) // 2, 0)
    window.geometry(f"{width}x{height}+{x}+{y}")


def center_on_parent(
    window: tk.Misc, parent: tk.Misc, width: int, height: int
) -> None:
    """相对于父窗口居中放置对话框。"""
    try:
        window.update_idletasks()
        parent.update_idletasks()
        sw = window.winfo_screenwidth()
        sh = window.winfo_screenheight()
        pw = parent.winfo_width()
        ph = parent.winfo_height()
        if pw <= 1 or ph <= 1:
            raise tk.TclError("parent not mapped")
        x = parent.winfo_rootx() + max((pw - width) // 2, 0)
        y = parent.winfo_rooty() + max((ph - height) // 2, 0)
    except tk.TclError:
        x = max((window.winfo_screenwidth() - width) // 2, 0)
        y = max((window.winfo_screenheight() - height) // 2, 0)
    x = min(max(x, 0), max(sw - width, 0))
    y = min(max(y, 0), max(sh - height, 0))
    window.geometry(f"{width}x{height}+{x}+{y}")


def set_window_icon(window: tk.Misc) -> None:
    """设置标题栏/任务栏窗口图标（打包后从资源目录读取 ICO）。"""
    if sys.platform != "win32":
        return
    from .config import resource_path

    icon = resource_path("liquid_detector/assets/app.ico")
    if not icon.exists():
        return
    try:
        window.iconbitmap(str(icon))
    except tk.TclError:
        pass
