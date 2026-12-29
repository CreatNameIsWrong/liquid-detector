# -*- coding: utf-8 -*-
"""pytest fixtures：全部为纯 Model 层，无 tkinter 导入。"""
from __future__ import annotations

import sqlite3
import shutil
import sys
import uuid
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from liquid_detector.models.db import init_db  # noqa: E402
from liquid_detector.models.repository import (  # noqa: E402
    DetectionRepository,
    UserRepository,
)
from liquid_detector.models.services import UserService  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def tmp_path():
    """工作区内临时目录（避免依赖系统 Temp，测试结束尽力清理）。"""
    base = PROJECT_ROOT / ".tmp" / "test-runs"
    base.mkdir(parents=True, exist_ok=True)
    directory = base / uuid.uuid4().hex
    directory.mkdir()
    yield directory
    shutil.rmtree(directory, ignore_errors=True)


@pytest.fixture
def conn():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    init_db(connection)
    yield connection
    connection.close()


@pytest.fixture
def user_service(conn):
    return UserService(UserRepository(conn))


@pytest.fixture
def detection_repo(conn):
    return DetectionRepository(conn)
