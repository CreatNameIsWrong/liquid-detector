# -*- coding: utf-8 -*-
"""View 层公共小工具：加载 .ui 的 Builder。"""
from __future__ import annotations

import pygubu

from ..common.config import ui_path


def build_ui(filename: str) -> pygubu.Builder:
    """按文件名加载打包/源码资源中的 .ui 定义。"""
    builder = pygubu.Builder()
    builder.add_from_file(str(ui_path(filename)))
    return builder
