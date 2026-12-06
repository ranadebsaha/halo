"""Google OAuth flow tests. The token exchange and the external Google ID-token
verifier are both monkeypatched; no real network call to Google happens and no
credential is read. Forged-signature tokens are proven rejected before any
cookie, user, identity, or session row is created."""

import sqlite3
import time
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.security import SESSION_COOKIE
from app.services import google_oauth

SECRET = "test-secret-0123456789abcdef0123456789"
GOOGLE_ENV = {
    "GOOGLE_CLIENT_ID": "test-client-id.apps.googleusercontent.com",
    "GOOGLE_CLIENT_SECRET": "test-client-secret",
    "GOOGLE_OAUTH_REDIRECT_URI": "http://localhost:8000/api/auth/google/callback",
    "FRONTEND_ORIGIN": "http://localhost:3000",
    "APP_SESSION_SECRET": SECRET,
}


def valid_claims(nonce: str, sub: str = "google-sub-123", email: str = "ada@example.com") -> dict:
    return {
        "iss": "https://accounts.google.com",
        "aud": GOOGLE_ENV["GOOGLE_CLIENT_ID"],
        "sub": sub,
        "email": email,
        "email_verified": True,
        "name": "Ada Lovelace",
        "nonce": nonce,
        "exp": int(time.time()) + 600,
        "iat": int(time.time()),
    }


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "test.db"))
    for key, value in GOOGLE_ENV.items():
        monkeypatch.setenv(key, value)
    return TestClient(app)


def start(client, next="/dashboard"):
    response = client.get("/api/auth/google/start", params={"next": next}, follow_redirects=False)
    assert response.status_code == 302
    return response.headers["location"]


def extract_state(url: str) -> str:
    return parse_qs(urlparse(url).query)["state"][0]


def extract_nonce(url: str) -> str:
    return parse_qs(urlparse(url).query)["nonce"][0]


def patch_flow(monkeypatch, claims: dict):
    """Patch the server-side code exchange and the external Google verifier.

    `verify_oauth2_token` is where the RS256 signature is checked against
    Google's published keys; tests replace it so no network request happens.
    """
    monkeypatch.setattr(
        google_oauth,
        "exchange_code",
        lambda settings, code, verifier: {"id_token": "opaque-id-token", "access_token": "never-exposed"},
    )
    monkeypatch.setattr(
        google_oauth.google_id_token,
        "verify_oauth2_token",
        lambda token, request, client_id: dict(claims),
    )


def patch_forged_verifier(monkeypatch):
    """Simulate Google's verifier rejecting a forged/self-signed token."""
    monkeypatch.setattr(
        google_oauth,
        "exchange_code",
        lambda settings, code, verifier: {"id_token": "forged-token", "access_token": "never-exposed"},
    )

    def reject(token, request, client_id):
        raise ValueError("Signature verification failed: forged or self-signed token")

    monkeypatch.setattr(google_oauth.google_id_token, "verify_oauth2_token", reject)


def db_counts(tmp_path_env, monkeypatch):
    import os

    path = os.environ["CAREER_AGENT_DB_PATH"]
    conn = sqlite3.connect(path)
    try:
        counts = {}
        for table in ("users", "oauth_identities", "sessions", "oauth_states"):
            counts[table] = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        return counts
    finally:
        conn.close()


def test_start_redirects_to_google_with_pkce_state_nonce_and_min_scopes(env):
    url = start(env)
    assert url.startswith(google_oauth.GOOGLE_AUTH_URL)
    q = parse_qs(urlparse(url).query)
    assert q["client_id"] == [GOOGLE_ENV["GOOGLE_CLIENT_ID"]]
    assert q["redirect_uri"] == [GOOGLE_ENV["GOOGLE_OAUTH_REDIRECT_URI"]]
    assert q["response_type"] == ["code"]
    assert set(q["scope"][0].split()) == {"openid", "email", "profile"}
    assert q["code_challenge_method"] == ["S256"]
    assert q["state"] and q["nonce"] and q["code_challenge"]


def test_missing_configuration_fails_loudly_without_mock_fallback(tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("APP_SESSION_SECRET", SECRET)
    for key in GOOGLE_ENV:
        monkeypatch.delenv(key, raising=False)
    client = TestClient(app)
    response = client.get("/api/auth/google/start", follow_redirects=False)
    assert response.status_code == 503
    assert "not configured" in response.json()["detail"]
    # and the mock seam is not a fallback
    monkeypatch.delenv("CAREER_AGENT_ENABLE_MOCK_AUTH", raising=False)
    assert client.post("/api/auth/mock-sign-in", json={"name": "x", "email": "x@y.z"}).status_code == 404


def test_invalid_redirect_uri_config_rejected(tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "test.db"))
    for key, value in GOOGLE_ENV.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("GOOGLE_OAUTH_REDIRECT_URI", "http://localhost:8000/api/auth/other")
    client = TestClient(app)
    assert client.get("/api/auth/google/start").status_code == 503


def test_full_callback_flow_signs_in_and_scopes_records(env, monkeypatch):
    url = start(env, next="/jobs")
    state = extract_state(url)
    patch_flow(monkeypatch, valid_claims(extract_nonce(url)))

    callback = env.get("/api/auth/google/callback", params={"code": "authcode", "state": state}, follow_redirects=False)
    assert callback.status_code == 302
    assert callback.headers["location"] == "http://localhost:3000/jobs"
    assert env.cookies.get(SESSION_COOKIE)

    me = env.get("/api/auth/me")
    assert me.status_code == 200 and me.json()["email"] == "ada@example.com"
    assert env.post("/api/records/targets", json={"kind": "role", "value": "SWE"}).status_code == 201
    assert len(env.get("/api/records/targets").json()) == 1


def test_state_replay_is_rejected(env, monkeypatch):
    url = start(env)
    state = extract_state(url)
    patch_flow(monkeypatch, valid_claims(extract_nonce(url)))
    first = env.get("/api/auth/google/callback", params={"code": "c1", "state": state}, follow_redirects=False)
    assert first.status_code == 302
    replay = env.get("/api/auth/google/callback", params={"code": "c2", "state": state}, follow_redirects=False)
    assert replay.status_code == 400


def test_unknown_state_rejected(env):
    response = env.get("/api/auth/google/callback", params={"code": "x", "state": "nope"}, follow_redirects=False)
    assert response.status_code == 400


def test_forged_signature_rejected_before_any_session_or_user_created(env, monkeypatch):
    url = start(env)
    state = extract_state(url)
    patch_forged_verifier(monkeypatch)
    response = env.get("/api/auth/google/callback", params={"code": "c", "state": state}, follow_redirects=False)
    assert response.status_code == 400
    assert not env.cookies.get(SESSION_COOKIE)
    counts = db_counts(None, monkeypatch)
    assert counts["users"] == 0
    assert counts["oauth_identities"] == 0
    assert counts["sessions"] == 0
    # state row is consumed even on failure
    assert counts["oauth_states"] == 0


@pytest.mark.parametrize(
    "mutate",
    [
        lambda c: c.update(iss="https://evil.example"),
        lambda c: c.update(aud="other-client"),
        lambda c: c.update(exp=int(time.time()) - 10),
        lambda c: c.update(nonce="wrong-nonce"),
        lambda c: c.update(sub=""),
        lambda c: c.pop("email_verified"),
        lambda c: c.update(email_verified=False),
    ],
)
def test_invalid_id_tokens_rejected(env, monkeypatch, mutate):
    url = start(env)
    state = extract_state(url)
    claims = valid_claims(extract_nonce(url))
    mutate(claims)
    patch_flow(monkeypatch, claims)
    response = env.get("/api/auth/google/callback", params={"code": "c", "state": state}, follow_redirects=False)
    assert response.status_code == 400
    assert not env.cookies.get(SESSION_COOKIE)
    counts = db_counts(None, monkeypatch)
    assert counts["users"] == 0 and counts["sessions"] == 0


def test_account_linking_by_subject_not_email(env, monkeypatch):
    # First sign-in: sub A with email ada@example.com
    url = start(env)
    state = extract_state(url)
    patch_flow(monkeypatch, valid_claims(extract_nonce(url), sub="sub-A", email="ada@example.com"))
    env.get("/api/auth/google/callback", params={"code": "c", "state": state}, follow_redirects=False)
    env.post("/api/auth/sign-out")

    # Second sign-in, same sub, different email claim -> same account
    url = start(env)
    state = extract_state(url)
    patch_flow(monkeypatch, valid_claims(extract_nonce(url), sub="sub-A", email="ada-changed@example.com"))
    env.get("/api/auth/google/callback", params={"code": "c", "state": state}, follow_redirects=False)
    assert env.get("/api/auth/me").json()["email"] == "ada@example.com"  # immutable link by sub
    env.post("/api/auth/sign-out")

    # Different sub, same email -> different account
    url = start(env)
    state = extract_state(url)
    patch_flow(monkeypatch, valid_claims(extract_nonce(url), sub="sub-B", email="ada@example.com"))
    env.get("/api/auth/google/callback", params={"code": "c", "state": state}, follow_redirects=False)
    assert env.get("/api/records/targets").json() == []  # new user sees no records of sub-A


def test_replayed_state_cannot_exchange_create_session_or_authenticate(env, monkeypatch):
    """A second use of the same state must not exchange a code, create a session,
    or authenticate — the atomic claim hands the state to exactly one callback."""
    url = start(env)
    state = extract_state(url)
    calls = {"exchange": 0}

    def counting_exchange(settings, code, verifier):
        calls["exchange"] += 1
        return {"id_token": "opaque-id-token", "access_token": "never-exposed"}

    monkeypatch.setattr(google_oauth, "exchange_code", counting_exchange)
    monkeypatch.setattr(
        google_oauth.google_id_token,
        "verify_oauth2_token",
        lambda token, request, client_id: valid_claims(extract_nonce(url)),
    )

    first = env.get("/api/auth/google/callback", params={"code": "c1", "state": state}, follow_redirects=False)
    assert first.status_code == 302
    assert calls["exchange"] == 1
    assert env.cookies.get(SESSION_COOKIE)
    env.post("/api/auth/sign-out")

    # replay from a cookie-less client: no exchange, no session, no auth
    replay_client = TestClient(app)
    replay = replay_client.get("/api/auth/google/callback", params={"code": "c2", "state": state}, follow_redirects=False)
    assert replay.status_code == 400
    assert calls["exchange"] == 1  # the code was never exchanged a second time
    assert not replay_client.cookies.get(SESSION_COOKIE)
    assert replay_client.get("/api/auth/me").status_code == 401
    counts = db_counts(None, monkeypatch)
    assert counts["sessions"] == 0  # sign-out removed the only session; replay created none


def test_concurrent_state_claim_has_exactly_one_winner(tmp_path):
    """Repository-level: many concurrent consumers of one state, exactly one wins."""
    import sqlite3
    import threading

    from app.db.migrations import migrate
    from app.db.repository import Repository

    db_path = tmp_path / "race.db"
    setup = sqlite3.connect(db_path)
    setup.row_factory = sqlite3.Row
    migrate(setup)
    setup.close()

    seed = sqlite3.connect(db_path)
    seed.row_factory = sqlite3.Row
    seed_repo = Repository(seed)
    seed_repo.create_oauth_state("the-state", "the-verifier", "the-nonce", "/dashboard")
    seed.close()

    results = []
    lock = threading.Lock()

    def claim():
        conn = sqlite3.connect(db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        try:
            row = Repository(conn).consume_oauth_state("the-state")
        finally:
            conn.close()
        with lock:
            results.append(row)

    threads = [threading.Thread(target=claim) for _ in range(16)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    winners = [r for r in results if r is not None]
    assert len(results) == 16
    assert len(winners) == 1  # exactly one callback obtained the row/verifier/nonce
    assert winners[0]["temp_verifier"] == "the-verifier"
    assert winners[0]["nonce"] == "the-nonce"
