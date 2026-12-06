"""Server-side token hashing. Session/state/verifier values are stored only as
HMAC-SHA256 hashes peppered with APP_SESSION_SECRET (read at runtime, never logged).
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets

SESSION_COOKIE = "career_agent_session"
SESSION_TTL_SECONDS = 7 * 24 * 3600
ROTATE_AFTER_SECONDS = 3600


def app_session_secret() -> str:
    secret = os.environ.get("APP_SESSION_SECRET", "")
    if len(secret) < 32:
        raise RuntimeError(
            "APP_SESSION_SECRET is missing or shorter than 32 characters; "
            "set it server-side (never in the frontend or logs)."
        )
    return secret


def new_token() -> str:
    return secrets.token_urlsafe(32)


def peppered_hash(value: str) -> str:
    return hmac.new(app_session_secret().encode("utf-8"), value.encode("utf-8"), hashlib.sha256).hexdigest()
