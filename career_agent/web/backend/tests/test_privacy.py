"""Task 13 privacy/retention review: provider configuration is server-only (a
sentinel key, endpoint URL, and model name must never appear in any response,
including error and validation responses), /api/health exposes only status+mock,
and DELETE /api/records/me revokes the server session and removes the user's
records. Raw resume content is rejected by the records API (see test_onboarding)."""

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app

from tests.conftest import sign_in

SENTINEL_URL = "http://sentinel-endpoint.invalid"
SENTINEL_MODEL = "sentinel-model-name"
SENTINEL_KEY = "sentinel-secret-key-do-not-leak"

CHAT_PAYLOAD = {"task": "career-guidance", "messages": [{"role": "user", "content": "Hi"}], "source_context": "ctx"}
RESUME_PAYLOAD = {"resume_text": "r", "target_role": "role", "source_context": "ctx"}
CALENDAR_PAYLOAD = {"event": {"title": "t", "start": "2026-12-13T09:00:00", "end": "2026-12-13T10:00:00"}, "source_context": "ctx"}
JOBS_PAYLOAD = {**RESUME_PAYLOAD, "job_descriptions": ["jd"]}
MAIL_PAYLOAD = {"message": "m", "source_context": "ctx"}
POSTS_PAYLOAD = {"status": "Selected/Offer/Winner", "details": "d", "source_context": "ctx"}
ROADMAP_PAYLOAD = {"goal": "g", "source_context": "ctx"}

MODEL_CALLS = [
    ("/api/chat", CHAT_PAYLOAD),
    ("/api/resume/diagnose", RESUME_PAYLOAD),
    ("/api/calendar", CALENDAR_PAYLOAD),
    ("/api/jobs/match", JOBS_PAYLOAD),
    ("/api/mail/triage", MAIL_PAYLOAD),
    ("/api/posts/draft", POSTS_PAYLOAD),
    ("/api/roadmap/suggest", ROADMAP_PAYLOAD),
]


def make_client(monkeypatch, tmp_path, mock: bool) -> TestClient:
    monkeypatch.setenv("CAREER_AGENT_MOCK", "true" if mock else "false")
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "privacy.db"))
    monkeypatch.setenv("CAREER_AGENT_ENABLE_MOCK_AUTH", "true")  # test seam only
    monkeypatch.setenv("APP_SESSION_SECRET", "test-secret-0123456789abcdef0123456789")
    monkeypatch.setenv("MODEL_BASE_URL", SENTINEL_URL)
    monkeypatch.setenv("MODEL_NAME", SENTINEL_MODEL)
    monkeypatch.setenv("MODEL_API_KEY", SENTINEL_KEY)
    client = TestClient(app, raise_server_exceptions=False)
    # Model routes require a session (Task 24); the provider config must still
    # never reach the response, signed in or not.
    sign_in(client, "privacy-review@example.com", "Privacy Review")
    return client


def assert_no_sentinels(text: str) -> None:
    assert SENTINEL_KEY not in text
    assert SENTINEL_URL not in text
    assert SENTINEL_MODEL not in text


def test_health_exposes_only_status_and_mock(monkeypatch, tmp_path):
    client = make_client(monkeypatch, tmp_path, mock=True)
    health = client.get("/api/health")
    assert health.status_code == 200
    assert set(health.json()) == {"status", "mock"}
    assert_no_sentinels(health.text)


def test_provider_config_never_leaks_in_live_mode(monkeypatch, tmp_path):
    client = make_client(monkeypatch, tmp_path, mock=False)

    def failing_post(*args, **kwargs):
        raise httpx.ConnectError("no network in tests")

    monkeypatch.setattr(httpx, "post", failing_post)
    assert_no_sentinels(client.get("/api/health").text)
    for path, payload in MODEL_CALLS:
        response = client.post(path, json=payload)
        assert response.status_code == 502
        assert_no_sentinels(response.text)
    invalid = client.post("/api/chat", json={"task": "not-a-task"})
    assert invalid.status_code == 422
    assert_no_sentinels(invalid.text)


def test_provider_config_never_leaks_in_mock_mode(monkeypatch, tmp_path):
    client = make_client(monkeypatch, tmp_path, mock=True)
    for path, payload in MODEL_CALLS:
        response = client.post(path, json=payload)
        assert response.status_code == 200
        assert_no_sentinels(response.text)


def test_live_chat_success_response_does_not_echo_provider_config(monkeypatch, tmp_path):
    client = make_client(monkeypatch, tmp_path, mock=False)

    class _Reply:
        def raise_for_status(self):
            return None

        def json(self):
            return {"choices": [{"message": {"content": "Use only the supplied source context."}}]}

    monkeypatch.setattr(httpx, "post", lambda *a, **k: _Reply())
    response = client.post("/api/chat", json=CHAT_PAYLOAD)
    assert response.status_code == 200
    assert response.json()["mock"] is False
    assert_no_sentinels(response.text)


def test_delete_me_revokes_session_and_removes_records(monkeypatch, tmp_path):
    client = make_client(monkeypatch, tmp_path, mock=True)
    assert client.post("/api/auth/mock-sign-in", json={"name": "Ada", "email": "ada@example.com"}).status_code == 200
    assert client.post("/api/records/targets", json={"kind": "role", "value": "SWE"}).status_code == 201
    assert client.get("/api/auth/me").status_code == 200
    assert len(client.get("/api/records/targets").json()) == 1

    deleted = client.delete("/api/records/me")
    assert deleted.status_code == 200
    assert deleted.json()["deleted"].get("targets", 0) >= 1
    # The session itself is gone: every authenticated route is now 401.
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/records/targets").status_code == 401
