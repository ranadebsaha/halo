"""Session security tests: hash-only rotating sessions, sign-out invalidation,
and the gated mock-auth test seam (404 in normal runtime)."""

import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.security import SESSION_COOKIE

SECRET = "test-secret-0123456789abcdef0123456789"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_MOCK", "true")
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("APP_SESSION_SECRET", SECRET)
    monkeypatch.setenv("CAREER_AGENT_ENABLE_MOCK_AUTH", "true")
    return TestClient(app), tmp_path


@pytest.fixture()
def plain_client(tmp_path, monkeypatch):
    """Normal local runtime: mock seam NOT enabled."""
    monkeypatch.setenv("CAREER_AGENT_MOCK", "true")
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("APP_SESSION_SECRET", SECRET)
    monkeypatch.delenv("CAREER_AGENT_ENABLE_MOCK_AUTH", raising=False)
    return TestClient(app)


def test_mock_seam_is_disabled_in_normal_runtime(plain_client):
    assert plain_client.post("/api/auth/mock-sign-in", json={"name": "Ada", "email": "ada@example.com"}).status_code == 404
    assert plain_client.post("/api/auth/mock-sign-out").status_code == 404


def test_sign_in_sets_httponly_cookie_and_hash_only_storage(client):
    c, tmp_path = client
    response = c.post("/api/auth/mock-sign-in", json={"name": "Ada Lovelace", "email": "ada@example.com"})
    assert response.status_code == 200
    token = response.cookies.get(SESSION_COOKIE)
    assert token and len(token) >= 32
    set_cookie = response.headers["set-cookie"]
    assert "HttpOnly" in set_cookie and "SameSite=lax" in set_cookie and "Path=/" in set_cookie

    db = sqlite3.connect(tmp_path / "test.db")
    rows = db.execute("SELECT token_hash FROM sessions").fetchall()
    assert len(rows) == 1 and rows[0][0] != token  # peppered hash only
    db.close()

    assert c.get("/api/auth/me").status_code == 200
    assert c.get("/api/auth/me").json() == {"name": "Ada Lovelace", "email": "ada@example.com"}
    assert c.get("/api/records/targets").status_code == 200


def test_sign_out_invalidates_session_and_clears_cookie(client):
    c, tmp_path = client
    c.post("/api/auth/mock-sign-in", json={"name": "Ada", "email": "ada@example.com"})
    token = c.cookies.get(SESSION_COOKIE)
    assert c.get("/api/records/targets").status_code == 200

    out = c.post("/api/auth/sign-out")
    assert out.status_code == 200 and out.json() == {"signed_out": True}
    assert c.get("/api/auth/me").status_code == 401
    assert c.get("/api/records/targets").status_code == 401

    db = sqlite3.connect(tmp_path / "test.db")
    assert db.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 0
    db.close()

    replay = TestClient(app)
    replay.cookies.set(SESSION_COOKIE, token)
    assert replay.get("/api/auth/me").status_code == 401


def test_expired_session_is_rejected(client, monkeypatch):
    c, tmp_path = client
    c.post("/api/auth/mock-sign-in", json={"name": "Ada", "email": "ada@example.com"})
    db = sqlite3.connect(tmp_path / "test.db")
    db.execute("UPDATE sessions SET expires_at = '2000-01-01T00:00:00+00:00'")
    db.commit()
    db.close()
    assert c.get("/api/auth/me").status_code == 401


def test_me_returns_only_safe_fields(client):
    c, _ = client
    c.post("/api/auth/mock-sign-in", json={"name": "Ada", "email": "ada@example.com"})
    body = c.get("/api/auth/me").json()
    assert set(body.keys()) == {"name", "email"}
