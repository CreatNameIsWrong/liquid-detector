# -*- coding: utf-8 -*-
"""SQLite 连接管理 + schema + 种子管理员。Model 层禁止 import tkinter。"""
from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

from ..common.config import db_path
from .security import hash_password

SCHEMA_VERSION = 2
ADMIN_USERNAME = "admin"
ADMIN_DEFAULT_PASSWORD = "123"

DDL = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    password_salt TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('admin', 'operator')),
    created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS detections (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    detected_at   TEXT NOT NULL,
    batch_no      TEXT NOT NULL,
    height        REAL,
    color         TEXT,
    status        TEXT NOT NULL CHECK (status IN ('正常', '异常')),
    error_message TEXT NOT NULL DEFAULT '',
    recipe_name   TEXT NOT NULL DEFAULT '',
    judgement     TEXT NOT NULL DEFAULT '',
    judgement_reason TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS recipes (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    name               TEXT NOT NULL UNIQUE COLLATE NOCASE,
    qualified_colors   TEXT NOT NULL DEFAULT '[]',
    unqualified_colors TEXT NOT NULL DEFAULT '[]',
    target_height      REAL NOT NULL,
    height_tolerance   REAL NOT NULL,
    created_at         TEXT NOT NULL,
    updated_at         TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_detections_detected_at
    ON detections (detected_at DESC);
CREATE INDEX IF NOT EXISTS idx_detections_batch_no
    ON detections (batch_no);
CREATE INDEX IF NOT EXISTS idx_detections_status
    ON detections (status);
CREATE INDEX IF NOT EXISTS idx_detections_color
    ON detections (color);
"""


def get_conn(path: str | Path | None = None) -> sqlite3.Connection:
    if path is None:
        path = db_path()
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn: sqlite3.Connection, seed_admin: bool = True) -> None:
    """幂等建表与种子数据：首次启动写入 admin / 123（加盐哈希）。"""
    conn.executescript(DDL)
    # 旧版本数据库（v1）升级：detections 表补充配方/判定字段；recipes 表由 DDL 幂等创建
    existing_columns = {
        row[1] for row in conn.execute("PRAGMA table_info(detections)").fetchall()
    }
    migration_columns = {
        "recipe_name": "recipe_name TEXT NOT NULL DEFAULT ''",
        "judgement": "judgement TEXT NOT NULL DEFAULT ''",
        "judgement_reason": "judgement_reason TEXT NOT NULL DEFAULT ''",
    }
    for column, ddl in migration_columns.items():
        if column not in existing_columns:
            conn.execute(f"ALTER TABLE detections ADD COLUMN {ddl}")
    if seed_admin:
        count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if count == 0:
            digest, salt = hash_password(ADMIN_DEFAULT_PASSWORD)
            conn.execute(
                "INSERT INTO users(username, password_hash, password_salt, role, created_at) "
                "VALUES (?, ?, ?, 'admin', ?)",
                (ADMIN_USERNAME, digest, salt, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
            )
    conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
    conn.commit()
