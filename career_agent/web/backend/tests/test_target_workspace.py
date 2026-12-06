"""Task 6 target-workspace persistence tests: user-scoped target roles/companies
CRUD, strict validation, cross-user isolation, profile goal/work-mode/focus
fields, and scoped deletion."""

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


def test_targets_require_session(client):
    assert client.get("/api/records/targets").status_code == 401
    assert client.post("/api/records/targets", json={"kind": "role", "value": "SWE"}).status_code == 401
    assert client.delete("/api/records/targets/1").status_code == 401


def test_target_role_and_company_crud_roundtrip(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    r1 = client.post("/api/records/targets", json={"kind": "role", "value": "Frontend Engineer"})
    c1 = client.post("/api/records/targets", json={"kind": "company", "value": "Acme"})
    assert r1.status_code == 201 and c1.status_code == 201

    targets = client.get("/api/records/targets").json()
    assert {(t["kind"], t["value"]) for t in targets} == {("role", "Frontend Engineer"), ("company", "Acme")}

    # delete only removes the addressed record
    rid = r1.json()["id"]
    assert client.delete(f"/api/records/targets/{rid}").status_code == 204
    remaining = client.get("/api/records/targets").json()
    assert [(t["kind"], t["value"]) for t in remaining] == [("company", "Acme")]
    assert client.delete(f"/api/records/targets/{rid}").status_code == 404


@pytest.mark.parametrize(
    "payload",
    [
        {"kind": "role", "value": ""},  # empty value
        {"kind": "role", "value": "   "},  # whitespace-only value... rejected by min_length after strip? no — min_length applies raw
        {"kind": "hobby", "value": "Chess"},  # invalid kind
        {"kind": "role"},  # missing value
        {"kind": "role", "value": "SWE", "user_id": 2},  # identity override attempt
        {"kind": "company", "value": "x" * 201},  # too long
    ],
)
def test_target_validation_rejects_malformed_bodies(client, payload):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    response = client.post("/api/records/targets", json=payload)
    assert response.status_code == 422
    assert client.get("/api/records/targets").json() == []


def test_targets_are_cross_user_isolated(client, tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "test.db"))
    a = TestClient(app)
    b = TestClient(app)
    sign_in(a, "ada@example.com", "Ada Lovelace")
    sign_in(b, "bob@example.com", "Bob Stone")

    a.post("/api/records/targets", json={"kind": "role", "value": "Data Scientist"})
    assert b.get("/api/records/targets").json() == []
    ada_target = a.get("/api/records/targets").json()[0]
    # B cannot delete A's target (server scope, not body/header identity)
    assert b.delete(f"/api/records/targets/{ada_target['id']}").status_code == 404
    assert len(a.get("/api/records/targets").json()) == 1


def test_profile_goal_work_mode_location_focus_roundtrip(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    assert client.get("/api/records/profile").json()["work_mode"] is None

    saved = client.put(
        "/api/records/profile",
        json={
            "goal": "Backend engineer at a startup",
            "work_mode": "Hybrid",
            "location": "Berlin",
            "preparation_focus": "DSA and system design",
            "headline": "CS graduate",
        },
    )
    assert saved.status_code == 200
    profile = client.get("/api/records/profile").json()
    assert profile["goal"] == "Backend engineer at a startup"
    assert profile["work_mode"] == "Hybrid"
    assert profile["location"] == "Berlin"
    assert profile["preparation_focus"] == "DSA and system design"

    # PUT is a full replace (the client always sends every field); omitted fields reset to null
    client.put("/api/records/profile", json={"work_mode": "Remote"})
    profile = client.get("/api/records/profile").json()
    assert profile["work_mode"] == "Remote"
    assert profile["goal"] is None

    # strict schema: unknown fields and identity overrides are 422
    assert client.put("/api/records/profile", json={"user_id": 99, "goal": "x"}).status_code == 422
    assert client.put("/api/records/profile", json={"score": 99}).status_code == 422


def test_profile_is_cross_user_isolated(client, tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "test.db"))
    a = TestClient(app)
    b = TestClient(app)
    sign_in(a, "ada@example.com", "Ada Lovelace")
    sign_in(b, "bob@example.com", "Bob Stone")
    a.put("/api/records/profile", json={"goal": "A's goal", "work_mode": "Remote"})
    assert b.get("/api/records/profile").json()["goal"] is None
    assert b.get("/api/records/profile").json()["work_mode"] is None


def test_delete_me_removes_targets_and_profile(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    client.post("/api/records/targets", json={"kind": "role", "value": "SWE"})
    client.post("/api/records/targets", json={"kind": "company", "value": "Acme"})
    client.put("/api/records/profile", json={"goal": "g", "work_mode": "Remote", "preparation_focus": "DSA"})

    result = client.delete("/api/records/me")
    assert result.status_code == 200
    deleted = result.json()["deleted"]
    assert deleted.get("targets", 0) >= 2
    assert deleted.get("profiles", 0) >= 1

    # session is gone too: nothing is readable afterwards
    assert client.get("/api/records/targets").status_code == 401
    assert client.get("/api/records/profile").status_code == 401
