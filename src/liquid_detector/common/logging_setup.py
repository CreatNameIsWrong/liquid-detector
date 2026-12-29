# -*- coding: utf-8 -*-
"""文件日志：按日分文件、保留 30 天、UTF-8。--windowed 下不加流处理器。"""
from __future__ import annotations

import logging
import sys
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path

from .config import log_dir

LOG_FILENAME = "app.log"


def current_log_file() -> Path:
    return log_dir() / LOG_FILENAME


def setup_logging(level: int = logging.INFO) -> Path:
    """配置根日志器，返回日志文件路径。可重复调用（会先清理旧处理器）。"""
    directory = log_dir()
    directory.mkdir(parents=True, exist_ok=True)
    logfile = directory / LOG_FILENAME

    root_logger = logging.getLogger()
    for handler in list(root_logger.handlers):
        root_logger.removeHandler(handler)
        try:
            handler.close()
        except Exception:
            pass

    handlers: list[logging.Handler] = [
        TimedRotatingFileHandler(
            logfile, when="midnight", backupCount=30, encoding="utf-8"
        )
    ]
    if sys.stderr is not None:  # 仅开发期加控制台输出；--windowed 下 stderr 为 None
        handlers.append(logging.StreamHandler())
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        handlers=handlers,
        force=True,
    )

    def excepthook(exc_type, exc, tb):
        logging.getLogger("root").error("未捕获异常", exc_info=(exc_type, exc, tb))

    sys.excepthook = excepthook
    return logfile
