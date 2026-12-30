# -*- coding: utf-8 -*-
"""领域规则：账号管理、批次号校验、时间与展示格式化。"""
from __future__ import annotations

import calendar
import re
from datetime import datetime
from typing import Any

from .errors import ValidationError
from .repository import UserRepository
from .security import hash_password, verify_password

ROLE_LABELS = {"admin": "管理员", "operator": "操作员"}
ROLE_VALUES = {v: k for k, v in ROLE_LABELS.items()}

USERNAME_RE = re.compile(r"^[A-Za-z0-9_\-\u4e00-\u9fff]{1,32}$")
BATCH_RE = re.compile(r"^[A-Za-z0-9_\-\u4e00-\u9fff]{1,32}$")


def validate_username(username: str) -> str:
    value = (username or "").strip()
    if not value:
        raise ValidationError("用户名不能为空。")
    if not USERNAME_RE.fullmatch(value):
        raise ValidationError("用户名需为 1–32 位中文、字母、数字、- 或 _。")
    return value


def validate_password(password: str) -> str:
    if not isinstance(password, str) or password == "":
        raise ValidationError("密码不能为空。")
    if len(password) > 64:
        raise ValidationError("密码长度不能超过 64 个字符。")
    if not password.strip():
        raise ValidationError("密码不能全部为空白字符。")
    return password


def validate_batch_no(batch_no: str) -> str:
    value = (batch_no or "").strip()
    if not value:
        raise ValidationError("请先输入批次号。")
    if not BATCH_RE.fullmatch(value):
        raise ValidationError("批次号需为 1–32 位中文、字母、数字、- 或 _。")
    return value


def load_role_label(role: str) -> str:
    return ROLE_LABELS.get(role, role)


def now_iso(moment: datetime | None = None) -> str:
    return (moment or datetime.now()).strftime("%Y-%m-%d %H:%M:%S")


def subtract_months(moment: datetime, months: int = 6) -> datetime:
    """日历月减法；日超出目标月天数时钳到月末。"""
    year = moment.year
    month = moment.month - months
    while month <= 0:
        month += 12
        year -= 1
    day = min(moment.day, calendar.monthrange(year, month)[1])
    return moment.replace(year=year, month=month, day=day)


def format_height(value: Any) -> str:
    if value is None or value == "":
        return "—"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if number.is_integer():
        return str(int(number))
    return str(number)


def format_text(value: Any) -> str:
    if value is None:
        return "—"
    text = str(value)
    return text if text.strip() else "—"


def detection_display_row(row: dict[str, Any]) -> dict[str, Any]:
    """把 detections 行转为两个表格所需的展示用字段。"""
    raw_recipe = str(row.get("recipe_name") or "").strip()
    raw_judgement = str(row.get("judgement") or "").strip()
    judgement = raw_judgement if raw_judgement in ("合格", "不合格") else "未判定"
    error = str(row.get("error_message") or "").strip()
    reason = str(row.get("judgement_reason") or "").strip()
    return {
        "id": row["id"],
        "detected_at": format_text(row.get("detected_at")),
        "batch_no": format_text(row.get("batch_no")),
        "height": format_height(row.get("height")),
        "color": format_text(row.get("color")),
        "status": format_text(row.get("status")),
        "recipe_name": raw_recipe if raw_recipe else "—",
        "judgement": judgement,
        "note": error or reason,
        "error_message": error,
        "judgement_reason": reason,
    }


class UserService:
    def __init__(self, repo: UserRepository):
        self.repo = repo

    def list_users(self) -> list[dict[str, Any]]:
        return self.repo.list_users()

    def authenticate(self, username: str, password: str) -> dict[str, Any] | None:
        name = (username or "").strip()
        if not name or not password:
            return None
        user = self.repo.get_by_username(name)
        if not user:
            return None
        if verify_password(password, user["password_salt"], user["password_hash"]):
            return user
        return None

    def create_user(self, username: str, password: str, role: str = "operator") -> int:
        name = validate_username(username)
        validate_password(password)
        if role not in ROLE_LABELS:
            raise ValidationError("账号角色无效。")
        if self.repo.get_by_username(name):
            raise ValidationError("用户名已存在。")
        digest, salt = hash_password(password)
        return self.repo.create_user(name, digest, salt, role, now_iso())

    def reset_password(self, user_id: int, new_password: str) -> None:
        validate_password(new_password)
        if self.repo.get_by_id(user_id) is None:
            raise ValidationError("账号不存在。")
        digest, salt = hash_password(new_password)
        self.repo.update_password(user_id, digest, salt)

    def change_password(self, user_id: int, current_password: str, new_password: str) -> None:
        user = self.repo.get_by_id(user_id)
        if not user:
            raise ValidationError("账号不存在。")
        if not verify_password(
            current_password or "", user["password_salt"], user["password_hash"]
        ):
            raise ValidationError("当前密码不正确。")
        validate_password(new_password)
        digest, salt = hash_password(new_password)
        self.repo.update_password(user_id, digest, salt)

    def delete_user(self, user_id: int, actor_id: int) -> None:
        target = self.repo.get_by_id(user_id)
        if not target:
            raise ValidationError("账号不存在。")
        if user_id == actor_id:
            raise ValidationError("不能删除当前登录的账号。")
        if target["role"] == "admin" and self.repo.count_admins() <= 1:
            raise ValidationError("至少需要保留一个管理员账号。")
        self.repo.delete_user(user_id)
