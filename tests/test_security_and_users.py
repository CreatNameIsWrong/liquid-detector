# -*- coding: utf-8 -*-
from __future__ import annotations

import pytest

from liquid_detector.models.errors import ValidationError
from liquid_detector.models.security import hash_password, verify_password


def test_password_hash_is_salted_and_verifiable():
    h1, s1 = hash_password("123")
    h2, s2 = hash_password("123")
    assert h1 != "123"
    assert h1 != h2
    assert s1 != s2
    assert len(s1) == 32
    assert verify_password("123", s1, h1)
    assert not verify_password("124", s1, h1)
    assert not verify_password("123", "zz", h1)
    assert not verify_password("123", s1, "not-a-hash")


def test_seed_admin_login(user_service):
    admin = user_service.authenticate("admin", "123")
    assert admin is not None
    assert admin["role"] == "admin"
    assert user_service.authenticate("ADMIN", "123") is not None
    assert user_service.authenticate("admin", "wrong") is None
    assert user_service.authenticate("", "123") is None
    assert user_service.authenticate("admin", "") is None
    assert user_service.repo.get_by_username("admin")["password_hash"] != "123"


def test_supports_multiple_accounts_and_validates_input(user_service):
    uid = user_service.create_user("操作员甲", "abc", "operator")
    assert uid > 1
    assert user_service.authenticate("操作员甲", "abc")["role"] == "operator"
    admin2 = user_service.create_user("admin2", "456", "admin")
    assert user_service.repo.get_by_id(admin2)["role"] == "admin"
    assert len(user_service.list_users()) == 3
    with pytest.raises(ValidationError, match="已存在"):
        user_service.create_user("Admin2", "789", "operator")
    with pytest.raises(ValidationError):
        user_service.create_user("bad name", "x", "operator")
    with pytest.raises(ValidationError):
        user_service.create_user("okname", "", "operator")
    with pytest.raises(ValidationError):
        user_service.create_user("okname", "   ", "operator")
    with pytest.raises(ValidationError):
        user_service.create_user("okname", "x", "superuser")


def test_change_and_reset_password(user_service):
    uid = user_service.create_user("op1", "old", "operator")
    with pytest.raises(ValidationError, match="当前密码"):
        user_service.change_password(uid, "wrong", "new")
    user_service.change_password(uid, "old", "new")
    assert user_service.authenticate("op1", "old") is None
    assert user_service.authenticate("op1", "new") is not None
    user_service.reset_password(uid, "reset-pw")
    assert user_service.authenticate("op1", "new") is None
    assert user_service.authenticate("op1", "reset-pw") is not None
    with pytest.raises(ValidationError):
        user_service.reset_password(uid, "")
    with pytest.raises(ValidationError):
        user_service.reset_password(99999, "x")


def test_delete_rules_protect_self_and_last_admin(user_service):
    admin = user_service.authenticate("admin", "123")
    operator_id = user_service.create_user("op1", "pw", "operator")
    with pytest.raises(ValidationError, match="当前登录"):
        user_service.delete_user(admin["id"], admin["id"])
    with pytest.raises(ValidationError, match="至少需要保留一个管理员"):
        user_service.delete_user(admin["id"], operator_id)
    user_service.delete_user(operator_id, admin["id"])
    assert user_service.authenticate("op1", "pw") is None
    admin2 = user_service.create_user("admin2", "pw", "admin")
    user_service.delete_user(admin["id"], admin2)
    assert user_service.repo.get_by_id(admin["id"]) is None
    with pytest.raises(ValidationError):
        user_service.delete_user(99999, admin2)
