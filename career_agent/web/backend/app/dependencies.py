"""Request dependencies: local SQLite connection and the authenticated user.

AUTHORITATIVE IDENTITY: the user is resolved from the server-side session cookie
(`career_agent_session`, HttpOnly) whose value is stored only as a peppered hash
in the `sessions` table. No frontend-provided identity (header, body field, or
localStorage) is ever consulted. Sessions rotate: after one hour the token is
replaced and the old hash deleted. Sign-out deletes the row and clears the cookie.

The legacy mock sign-in endpoints exist only when CAREER_AGENT_ENABLE_MOCK_AUTH=true
(test seam, default off) and write into the same `sessions` table.

RETENTION/DELETION: local dev database at git-ignored .runtime/ (override
CAREER_AGENT_DB_PATH). DELETE /api/records/me removes every record of the
authenticated user (including sessions and OAuth identities) plus the user row.
"""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Depends, HTTPException, Request, Response

from .db.migrations import migrate
from .db.repository import Repository
from .security import ROTATE_AFTER_SECONDS, SESSION_COOKIE, peppered_hash

try:
    import sqlite3 as _sqlite3  # noqa: F401
except ImportError as error:  # pragma: no cover
    raise RuntimeError(
        "Local persistence dependency unavailable: Python's stdlib sqlite3 module could not be imported."
    ) from error

DB_PATH_ENV = "CAREER_AGENT_DB_PATH"
DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / ".runtime" / "career_agent.db"


def db_path() -> Path:
    override = os.environ.get(DB_PATH_ENV, "").strip()
    return Path(override) if override else DEFAULT_DB_PATH


def get_db() -> Iterator[sqlite3.Connection]:
    path = db_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        # One fresh connection per request, never shared/global. FastAPI's sync
        # dependency lifecycle can hand the request across AnyIO worker threads
        # (get_current_user / cleanup), so check_same_thread=False is required;
        # the connection is still request-local and closed in the finally below.
        # timeout=10 lets concurrent local browser requests wait out a writer
        # instead of failing immediately (SQLite serializes writers itself).
        conn = sqlite3.connect(path, check_same_thread=False, timeout=10.0)
    except sqlite3.Error as error:
        raise RuntimeError(f"Local persistence unavailable at {path}: {error}") from error
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        migrate(conn)
        yield conn
    finally:
        conn.close()


def get_repository(conn: sqlite3.Connection = Depends(get_db)) -> Repository:
    return Repository(conn)


def _set_session_cookie(response: Response, token: str, secure: bool) -> None:
    from .security import SESSION_TTL_SECONDS

    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        secure=secure,
        path="/",
    )


def set_session_cookie(response: Response, token: str, secure: bool) -> None:
    _set_session_cookie(response, token, secure)


def get_current_user(
    request: Request,
    response: Response,
    repo: Repository = Depends(get_repository),
) -> dict:
    """Resolve the authenticated user from the session cookie, rotating the token
    if the session is older than ROTATE_AFTER_SECONDS."""
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise HTTPException(status_code=401, detail="Sign-in required: no session cookie.")
    row = repo.get_session_row(token)
    if not row:
        raise HTTPException(status_code=401, detail="Invalid session; sign in again.")
    now = datetime.now(timezone.utc)
    if row["expires_at"] < now.isoformat():
        repo.delete_session(token)
        raise HTTPException(status_code=401, detail="Session expired; sign in again.")
    user = repo.get_user_by_id(row["user_id"])
    if user is None:
        raise HTTPException(status_code=401, detail="Session user not found; sign in again.")
    created = datetime.fromisoformat(row["created_at"])
    if (now - created).total_seconds() > ROTATE_AFTER_SECONDS:
        new_token = repo.rotate_session(token)
        if new_token:
            from .services.google_oauth import oauth_settings

            try:
                secure = oauth_settings()["secure_cookies"]
            except RuntimeError:
                secure = False  # local HTTP dev without OAuth env
            _set_session_cookie(response, new_token, secure)
    return user
