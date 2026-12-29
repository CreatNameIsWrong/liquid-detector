# -*- coding: utf-8 -*-
"""密码安全工具：PBKDF2-HMAC-SHA256 加盐哈希（标准库）。"""
from __future__ import annotations

import hashlib
import hmac
import secrets

PBKDF2_ITERATIONS = 120_000
PBKDF2_ALGORITHM = "sha256"


def hash_password(password: str, salt: bytes | str | None = None) -> tuple[str, str]:
    """返回 (password_hash_hex, salt_hex)。"""
    if salt is None:
        salt_bytes = secrets.token_bytes(16)
    elif isinstance(salt, str):
        salt_bytes = bytes.fromhex(salt)
    else:
        salt_bytes = salt
    digest = hashlib.pbkdf2_hmac(
        PBKDF2_ALGORITHM,
        password.encode("utf-8"),
        salt_bytes,
        PBKDF2_ITERATIONS,
    ).hex()
    return digest, salt_bytes.hex()


def verify_password(password: str, salt_hex: str, password_hash: str) -> bool:
    """常量时间比较；哈希/盐损坏时返回 False，不抛致命异常。"""
    try:
        salt = bytes.fromhex(salt_hex)
        candidate, _ = hash_password(password, salt)
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(candidate, password_hash)
