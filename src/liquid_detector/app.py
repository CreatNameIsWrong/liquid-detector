# -*- coding: utf-8 -*-
"""应用装配入口。顺序敏感：DPI → 日志 → Tk → 字体/样式 → 数据 → UI → mainloop"""
from __future__ import annotations

import io
import logging
import sys
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import messagebox
from typing import Any, Callable

from .common.config import APP_ID, APP_TITLE, APP_VERSION, get_app_home
from .common.logging_setup import current_log_file, setup_logging
from .common.ui import setup_dpi, setup_fonts, setup_style
from .controllers.app_controller import AppController
from .models.config_store import ConfigStore
from .models.db import get_conn, init_db
from .models.mock_service import MockAlgorithmServer

log = logging.getLogger(__name__)


def _guard_std_streams() -> None:
    """--windowed 下 stdout/stderr 为 None，做兜底避免第三方 print 崩溃。"""
    if sys.stdout is None:
        sys.stdout = io.StringIO()
    if sys.stderr is None:
        sys.stderr = io.StringIO()


def build_app(
    root: tk.Tk,
    *,
    messagebox_module: Any = None,
    filedialog_module: Any = None,
    modal_dialogs: bool = True,
    now_fn: Callable[[], datetime] | None = None,
    start_mock: bool = True,
) -> AppController:
    """与生产一致的组装函数；测试通过环境变量重定向用户数据目录。"""
    setup_fonts()
    setup_style(root)
    conn = get_conn()
    init_db(conn)
    config_store = ConfigStore()

    mock_server: MockAlgorithmServer | None = None
    if start_mock:
        candidate = MockAlgorithmServer()
        try:
            candidate.start()
            mock_server = candidate
        except Exception:
            log.exception("内置模拟算法服务启动失败")
            try:
                candidate.stop()
            except Exception:
                pass

    app = AppController(
        root,
        conn=conn,
        config_store=config_store,
        mock_server=mock_server,
        messagebox_module=messagebox_module,
        filedialog_module=filedialog_module,
        modal_dialogs=modal_dialogs,
        now_fn=now_fn,
    )
    app.start()
    return app


def main() -> int:
    _guard_std_streams()
    setup_dpi(APP_ID)
    setup_logging()
    log.info("液体检测软件启动，版本=%s，数据目录=%s", APP_VERSION, get_app_home())
    root = tk.Tk()
    root.withdraw()
    root.title(APP_TITLE)

    def ui_excepthook(exc_type, exc, tb):
        log.error("UI 回调异常", exc_info=(exc_type, exc, tb))
        try:
            messagebox.showerror(
                "程序出错",
                f"{exc}\n\n详情请查看日志：\n{current_log_file()}",
            )
        except Exception:
            pass

    root.report_callback_exception = ui_excepthook
    app: AppController | None = None
    try:
        app = build_app(root)
        log.info("应用启动完成")
        root.mainloop()
    finally:
        if app is not None:
            app.dispose()
        try:
            root.destroy()
        except tk.TclError:
            pass
    return 0
