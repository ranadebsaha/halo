"""Task 8 diagnostic-attempt persistence tests: user-scoped create/list,
strict validation, and cross-user isolation."""

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_MOCK", "true")
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("CAREER_AGENT_ENABLE_MOCK_AUTH", "true")  # test seam only
    monkeypatch.setenv("APP_SESSION_SECRET", "test-secret-0123456789abcdef0123456789")
    return TestClient(app)


def sign_in(c: TestClient, email: str, name: str) -> None:
    assert c.post("/api/auth/mock-sign-in", json={"name": name, "email": email}).status_code == 200


def test_diagnostic_attempts_require_session(client):
    assert client.get("/api/records/diagnostic-attempts").status_code == 401
    assert client.post("/api/records/diagnostic-attempts", json={"role": "SWE", "answers": {"q1": "a"}}).status_code == 401


def test_diagnostic_attempt_create_and_list_roundtrip(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    answers = {f"q{i}": f"answer {i}" for i in range(1, 6)}
    created = client.post("/api/records/diagnostic-attempts", json={"role": "Backend Engineer", "answers": answers})
    assert created.status_code == 201
    body = created.json()
    assert body["role"] == "Backend Engineer"
    assert body["answers"] == answers
    assert body["created_at"]

    listed = client.get("/api/records/diagnostic-attempts").json()
    assert len(listed) == 1
    assert listed[0]["answers"] == answers

    # a second (revision) attempt is stored separately
    client.post("/api/records/diagnostic-attempts", json={"role": "Backend Engineer", "answers": {"q1": "revised"}})
    assert len(client.get("/api/records/diagnostic-attempts").json()) == 2


@pytest.mark.parametrize(
    "payload",
    [
        {"role": "SWE"},  # missing answers
        {"role": "SWE", "answers": {}},  # empty answers
        {"role": "SWE", "answers": {"q1": "  "}},  # blank answer value
        {"role": "SWE", "answers": {"  ": "x"}},  # blank answer key
        {"role": "   ", "answers": {"q1": "a"}},  # blank role
        {"answers": {"q1": "a"}},  # missing role
        {"role": "SWE", "answers": {"q1": "a"}, "user_id": 2},  # identity override
        {"role": "SWE", "answers": {f"q{i}": "a" for i in range(12)}},  # too many answers
    ],
)
def test_diagnostic_validation_rejects_malformed_bodies(client, payload):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    response = client.post("/api/records/diagnostic-attempts", json=payload)
    assert response.status_code == 422
    assert client.get("/api/records/diagnostic-attempts").json() == []


def test_diagnostic_attempts_are_cross_user_isolated(client, tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "test.db"))
    a = TestClient(app)
    b = TestClient(app)
    sign_in(a, "ada@example.com", "Ada Lovelace")
    sign_in(b, "bob@example.com", "Bob Stone")

    a.post("/api/records/diagnostic-attempts", json={"role": "SWE", "answers": {"q1": "ada answer"}})
    assert b.get("/api/records/diagnostic-attempts").json() == []
    assert len(a.get("/api/records/diagnostic-attempts").json()) == 1


def test_delete_me_removes_diagnostic_attempts(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    client.post("/api/records/diagnostic-attempts", json={"role": "SWE", "answers": {"q1": "a"}})
    deleted = client.delete("/api/records/me").json()["deleted"]
    assert deleted.get("diagnostic_attempts", 0) >= 1
    assert client.get("/api/records/diagnostic-attempts").status_code == 401
