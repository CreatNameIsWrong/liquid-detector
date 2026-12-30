# -*- coding: utf-8 -*-
"""Repository：SQL 全部收敛于此，值一律 ? 参数化。"""
from __future__ import annotations

import sqlite3
from typing import Any


def _like_pattern(term: str) -> str:
    """SQLite LIKE 子串匹配，转义通配符（ESCAPE '!'）。"""
    escaped = term.replace("!", "!!").replace("%", "!%").replace("_", "!_")
    return f"%{escaped}%"


class UserRepository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def list_users(self) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT id, username, role, created_at FROM users "
            "ORDER BY CASE role WHEN 'admin' THEN 0 ELSE 1 END, username COLLATE NOCASE"
        ).fetchall()
        return [dict(r) for r in rows]

    def get_by_username(self, username: str) -> dict[str, Any] | None:
        row = self.conn.execute(
            "SELECT * FROM users WHERE username = ? COLLATE NOCASE", (username,)
        ).fetchone()
        return dict(row) if row else None

    def get_by_id(self, user_id: int) -> dict[str, Any] | None:
        row = self.conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return dict(row) if row else None

    def create_user(
        self,
        username: str,
        password_hash: str,
        password_salt: str,
        role: str,
        created_at: str,
    ) -> int:
        cur = self.conn.execute(
            "INSERT INTO users(username, password_hash, password_salt, role, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (username, password_hash, password_salt, role, created_at),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def update_password(self, user_id: int, password_hash: str, password_salt: str) -> bool:
        cur = self.conn.execute(
            "UPDATE users SET password_hash = ?, password_salt = ? WHERE id = ?",
            (password_hash, password_salt, user_id),
        )
        self.conn.commit()
        return cur.rowcount > 0

    def delete_user(self, user_id: int) -> bool:
        cur = self.conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
        self.conn.commit()
        return cur.rowcount > 0

    def count_users(self) -> int:
        return int(self.conn.execute("SELECT COUNT(*) FROM users").fetchone()[0])

    def count_admins(self) -> int:
        return int(
            self.conn.execute("SELECT COUNT(*) FROM users WHERE role = 'admin'").fetchone()[0]
        )


class DetectionRepository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def insert(
        self,
        *,
        detected_at: str,
        batch_no: str,
        height: float | None,
        color: str | None,
        status: str,
        error_message: str = "",
        recipe_name: str = "",
        judgement: str = "",
        judgement_reason: str = "",
    ) -> int:
        cur = self.conn.execute(
            "INSERT INTO detections(detected_at, batch_no, height, color, status, "
            "error_message, recipe_name, judgement, judgement_reason) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                detected_at,
                batch_no,
                height,
                color,
                status,
                error_message,
                recipe_name,
                judgement,
                judgement_reason,
            ),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def get_by_id(self, record_id: int) -> dict[str, Any] | None:
        row = self.conn.execute(
            "SELECT * FROM detections WHERE id = ?", (record_id,)
        ).fetchone()
        return dict(row) if row else None

    def latest(self, limit: int = 20) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM detections ORDER BY detected_at DESC, id DESC LIMIT ?",
            (int(limit),),
        ).fetchall()
        return [dict(r) for r in rows]

    @staticmethod
    def _build_where(filters: dict[str, Any] | None) -> tuple[str, list[Any]]:
        f = filters or {}
        clauses: list[str] = []
        params: list[Any] = []
        start = str(f.get("start_date", "") or "").strip()
        end = str(f.get("end_date", "") or "").strip()
        batch = str(f.get("batch", "") or "").strip()
        color = str(f.get("color", "") or "").strip()
        status = str(f.get("status", "") or "").strip()
        if start:
            clauses.append("detected_at >= ?")
            params.append(f"{start} 00:00:00")
        if end:
            clauses.append("detected_at <= ?")
            params.append(f"{end} 23:59:59")
        if batch:
            clauses.append("batch_no LIKE ? ESCAPE '!'")
            params.append(_like_pattern(batch))
        if color:
            clauses.append("color LIKE ? ESCAPE '!'")
            params.append(_like_pattern(color))
        if status and status != "全部":
            clauses.append("status = ?")
            params.append(status)
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        return where, params

    def query_page(
        self,
        filters: dict[str, Any] | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[dict[str, Any]], int, int]:
        """返回 (当前页记录, 总条数, 实际页码)。页码越界时自动收敛。"""
        if page_size <= 0:
            raise ValueError("page_size must be positive")
        where, params = self._build_where(filters)
        total = int(
            self.conn.execute("SELECT COUNT(*) FROM detections" + where, params).fetchone()[0]
        )
        total_pages = max(1, (total + page_size - 1) // page_size)
        page = min(max(1, int(page)), total_pages)
        rows = self.conn.execute(
            "SELECT * FROM detections"
            + where
            + " ORDER BY detected_at DESC, id DESC LIMIT ? OFFSET ?",
            [*params, page_size, (page - 1) * page_size],
        ).fetchall()
        return [dict(r) for r in rows], total, page

    def list_for_export(self, filters: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        where, params = self._build_where(filters)
        rows = self.conn.execute(
            "SELECT * FROM detections"
            + where
            + " ORDER BY detected_at DESC, id DESC",
            params,
        ).fetchall()
        return [dict(r) for r in rows]

    def purge_before(self, cutoff_iso: str) -> int:
        cur = self.conn.execute(
            "DELETE FROM detections WHERE detected_at < ?", (cutoff_iso,)
        )
        self.conn.commit()
        return int(cur.rowcount)

    def count(self) -> int:
        return int(self.conn.execute("SELECT COUNT(*) FROM detections").fetchone()[0])
