"""Password and opaque-session primitives with no secret logging."""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re
import secrets
from datetime import datetime, timedelta, timezone

_PASSWORD_ITERATIONS = 600_000
_PASSWORD_PATTERN = re.compile(r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d).{10,128}$")


def password_is_strong(password: str) -> bool:
    return bool(_PASSWORD_PATTERN.match(password))


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, _PASSWORD_ITERATIONS
    )
    return "pbkdf2_sha256${}${}${}".format(
        _PASSWORD_ITERATIONS,
        base64.urlsafe_b64encode(salt).decode("ascii"),
        base64.urlsafe_b64encode(digest).decode("ascii"),
    )


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, raw_iterations, raw_salt, raw_digest = encoded.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        expected = base64.urlsafe_b64decode(raw_digest)
        actual = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            base64.urlsafe_b64decode(raw_salt),
            int(raw_iterations),
        )
        return hmac.compare_digest(actual, expected)
    except (TypeError, ValueError):
        return False


def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def session_expiry() -> datetime:
    raw = os.getenv("V2_SESSION_TTL_SECONDS", "28800")
    try:
        seconds = max(900, min(int(raw), 604_800))
    except ValueError:
        seconds = 28_800
    return datetime.now(timezone.utc) + timedelta(seconds=seconds)


def session_max_age() -> int:
    return max(0, int((session_expiry() - datetime.now(timezone.utc)).total_seconds()))


def secure_cookie_enabled() -> bool:
    return os.getenv("V2_COOKIE_SECURE", "false").strip().casefold() in {
        "1",
        "true",
        "yes",
    }

