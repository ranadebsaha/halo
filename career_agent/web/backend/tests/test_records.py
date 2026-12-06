"""User-scoped persistence tests on top of the server-owned mock session:
cross-user isolation, forged-identity rejection, scoped deletion, strict
validation, and opportunity/event CRUD."""

import pytest
from fastapi.testclient import TestClient

from app.main import app

FORGED_B_HEADER = {"X-Mock-User-Email": "bob@example.com", "X-Mock-User-Name": "Bob Stone"}


@pytest.fixture()
def store_client(tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_MOCK", "true")
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("CAREER_AGENT_ENABLE_MOCK_AUTH", "true")  # test seam only
    monkeypatch.setenv("APP_SESSION_SECRET", "test-secret-0123456789abcdef0123456789")
    for var in ("MODEL_BASE_URL", "MODEL_NAME", "MODEL_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    return TestClient(app)


def sign_in(client: TestClient, email: str, name: str) -> None:
    response = client.post("/api/auth/mock-sign-in", json={"name": name, "email": email})
    assert response.status_code == 200


def test_records_require_server_session_cookie(store_client):
    response = store_client.get("/api/records/targets")
    assert response.status_code == 401
    assert "no session cookie" in response.json()["detail"]


def test_forged_mock_user_header_cannot_switch_ownership(store_client):
    sign_in(store_client, "ada@example.com", "Ada Lovelace")

    # A forged identity header must be ignored: the record is still owned by the
    # cookie-authenticated user (Ada), never by the header's email.
    created = store_client.post(
        "/api/records/targets", json={"kind": "role", "value": "SWE"}, headers=FORGED_B_HEADER
    )
    assert created.status_code == 201
    assert [t["value"] for t in store_client.get("/api/records/targets").json()] == ["SWE"]

    # Without any cookie, the same forged header is a 401 — no identity at all.
    anon = TestClient(app)
    response = anon.post("/api/records/targets", json={"kind": "role", "value": "PM"}, headers=FORGED_B_HEADER)
    assert response.status_code == 401


def test_manipulated_client_identity_cannot_access_other_users_records(tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_MOCK", "true")
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("CAREER_AGENT_ENABLE_MOCK_AUTH", "true")
    monkeypatch.setenv("APP_SESSION_SECRET", "test-secret-0123456789abcdef0123456789")
    client_a = TestClient(app)
    client_b = TestClient(app)
    sign_in(client_a, "ada@example.com", "Ada Lovelace")
    sign_in(client_b, "bob@example.com", "Bob Stone")
    client_a.post("/api/records/targets", json={"kind": "company", "value": "Acme"})

    # A signs in again with a manipulated display name; the backend user (by email) is unchanged.
    client_a.post("/api/auth/mock-sign-in", json={"name": "Mallory", "email": "ada@example.com"})
    assert [t["value"] for t in client_a.get("/api/records/targets").json()] == ["Acme"]

    # B (or anyone claiming to be B via headers) cannot see or delete A's records.
    assert client_b.get("/api/records/targets").json() == []
    target_id = client_a.get("/api/records/targets").json()[0]["id"]
    assert client_b.delete(f"/api/records/targets/{target_id}").status_code == 404
    assert client_b.delete(f"/api/records/targets/{target_id}", headers=FORGED_B_HEADER).status_code == 404


def test_crud_roundtrip_scoped_to_authenticated_user(store_client):
    sign_in(store_client, "ada@example.com", "Ada Lovelace")
    created = store_client.post("/api/records/targets", json={"kind": "role", "value": "SWE"})
    assert created.status_code == 201
    assert created.json()["value"] == "SWE"
    assert [t["value"] for t in store_client.get("/api/records/targets").json()] == ["SWE"]
    assert store_client.patch("/api/records/roadmap/999", json={"done": True}).status_code == 404


def test_delete_me_is_scoped_and_covers_opportunities_and_events(store_client):
    sign_in(store_client, "ada@example.com", "Ada Lovelace")
    store_client.post("/api/records/targets", json={"kind": "role", "value": "SWE"})
    source = store_client.post(
        "/api/records/sources", json={"kind": "job", "title": "JD", "url": "https://example.invalid/jd"}
    ).json()
    store_client.post(
        "/api/records/opportunities",
        json={"title": "SWE @ Acme", "kind": "job", "url": "https://example.invalid/jd", "source_id": source["id"]},
    )
    store_client.post(
        "/api/records/events",
        json={"title": "Interview", "start": "2026-12-12T10:00:00", "end": "2026-12-12T11:00:00", "source_id": source["id"]},
    )

    result = store_client.delete("/api/records/me")
    assert result.status_code == 200
    deleted = result.json()["deleted"]
    assert deleted["users"] == 1
    assert deleted["targets"] == 1
    assert deleted["sources"] == 1
    assert deleted["opportunities"] == 1
    assert deleted["events"] == 1
    assert deleted["sessions"] >= 1
    assert deleted["oauth_identities"] == 0

    # After deletion the cookie no longer resolves a user.
    assert store_client.get("/api/records/targets").status_code == 401
    assert store_client.get("/api/auth/me").status_code == 401


@pytest.mark.parametrize(
    "path,payload",
    [
        ("/api/records/targets", {"kind": "invalid-kind", "value": "x"}),
        ("/api/records/targets", {"kind": "role"}),
        ("/api/records/resume-metadata", {"file_name": "cv.pdf", "file_type": "pdf", "size_bytes": -1}),
        ("/api/records/resume-metadata", {"file_name": "cv.pdf", "file_type": "pdf", "size_bytes": 51 * 1024 * 1024}),
        ("/api/records/sources", {"kind": "job", "title": "t", "url": ""}),
        ("/api/records/social-drafts", {"platform": "tiktok", "content": "hi"}),
        ("/api/records/mail-triage", {"status": "Maybe", "evidence": ["x"]}),
        ("/api/records/targets", {"kind": "role", "value": "SWE", "user_id": 2}),
        ("/api/records/opportunities", {"title": "x", "kind": "job", "source_id": 42}),
        ("/api/records/events", {"title": "x", "start": "", "end": "2026-12-12T11:00:00"}),
        ("/api/records/events", {"title": "x", "start": "2026-12-12T10:00:00", "end": "2026-12-12T11:00:00", "reminder_minutes": -1}),
    ],
)
def test_malformed_or_identity_override_bodies_are_rejected(store_client, path, payload):
    sign_in(store_client, "ada@example.com", "Ada Lovelace")
    response = store_client.post(path, json=payload)
    assert response.status_code in (404, 422)
    assert store_client.get("/api/records/targets").json() == []


def test_put_routes_also_reject_body_user_id(store_client):
    sign_in(store_client, "ada@example.com", "Ada Lovelace")
    response = store_client.put("/api/records/onboarding", json={"answers": {"q1": "a"}, "user_id": 1})
    assert response.status_code == 422
    assert store_client.get("/api/records/onboarding").json()["answers"] == {}


def test_opportunity_and_event_crud_are_user_scoped(tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_MOCK", "true")
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("CAREER_AGENT_ENABLE_MOCK_AUTH", "true")
    monkeypatch.setenv("APP_SESSION_SECRET", "test-secret-0123456789abcdef0123456789")
    client_a = TestClient(app)
    client_b = TestClient(app)
    sign_in(client_a, "ada@example.com", "Ada Lovelace")
    sign_in(client_b, "bob@example.com", "Bob Stone")

    source = client_a.post(
        "/api/records/sources", json={"kind": "event", "title": "Hackathon", "url": "https://example.invalid/h"}
    ).json()

    opp = client_a.post(
        "/api/records/opportunities",
        json={"title": "Hackathon 2026", "kind": "hackathon", "organization": "Acme", "url": "https://example.invalid/h", "source_id": source["id"]},
    )
    assert opp.status_code == 201 and opp.json()["source_id"] == source["id"]
    event = client_a.post(
        "/api/records/events",
        json={"title": "Hackathon day 1", "start": "2026-12-13T09:00:00", "end": "2026-12-13T18:00:00", "source_id": source["id"]},
    )
    assert event.status_code == 201 and event.json()["reminder_minutes"] == 1440

    # B sees neither, cannot delete them, and cannot reference A's source.
    assert client_b.get("/api/records/opportunities").json() == []
    assert client_b.get("/api/records/events").json() == []
    assert client_b.delete(f"/api/records/opportunities/{opp.json()['id']}").status_code == 404
    assert client_b.delete(f"/api/records/events/{event.json()['id']}").status_code == 404
    bad = client_b.post(
        "/api/records/opportunities", json={"title": "x", "kind": "job", "source_id": source["id"]}
    )
    assert bad.status_code == 422

    # A can delete its own records.
    assert client_a.delete(f"/api/records/opportunities/{opp.json()['id']}").status_code == 204
    assert client_a.delete(f"/api/records/events/{event.json()['id']}").status_code == 204
    assert client_a.get("/api/records/opportunities").json() == []


def test_opportunity_and_event_lists_carry_source_provenance(store_client):
    sign_in(store_client, "ada@example.com", "Ada Lovelace")
    source = store_client.post(
        "/api/records/sources", json={"kind": "job", "title": "Acme jobs page", "url": "https://acme.example/jobs"}
    ).json()
    store_client.post(
        "/api/records/opportunities",
        json={"title": "SWE role", "kind": "job", "organization": "Acme", "url": "https://acme.example/jobs/swe", "source_id": source["id"]},
    )
    store_client.post(
        "/api/records/events",
        json={"title": "Info session", "start": "2026-12-12T17:00:00", "end": "2026-12-12T18:00:00", "source_id": source["id"]},
    )
    store_client.post("/api/records/opportunities", json={"title": "No source", "kind": "other"})

    opps = store_client.get("/api/records/opportunities").json()
    assert opps[0]["source_title"] == "Acme jobs page"
    assert opps[0]["source_url"] == "https://acme.example/jobs"
    assert opps[1]["source_title"] is None and opps[1]["source_url"] is None  # no source -> nulls, not invented

    events = store_client.get("/api/records/events").json()
    assert events[0]["source_title"] == "Acme jobs page"
    assert events[0]["source_url"] == "https://acme.example/jobs"


def test_full_entity_roundtrips(store_client):
    sign_in(store_client, "ada@example.com", "Ada Lovelace")
    assert store_client.put("/api/records/profile", json={"headline": "CS grad", "goal": "SWE"}).json()["goal"] == "SWE"
    assert store_client.put("/api/records/onboarding", json={"answers": {"q1": "a"}}).json()["answers"] == {"q1": "a"}
    meta = store_client.post("/api/records/resume-metadata", json={"file_name": "cv.pdf", "file_type": "application/pdf", "size_bytes": 12345})
    assert meta.status_code == 201
    assert store_client.post("/api/records/diagnostic-attempts", json={"role": "SWE", "answers": {"q1": "a"}}).status_code == 201
    source = store_client.post(
        "/api/records/sources", json={"kind": "practice", "title": "DSA practice", "url": "https://example.invalid/dsa"}
    ).json()
    item = store_client.post("/api/records/roadmap", json={"title": "DSA basics", "source_id": source["id"]}).json()
    patched = store_client.patch(f"/api/records/roadmap/{item['id']}", json={"done": True})
    assert patched.json()["done"] == 1 and patched.json()["completed_at"]
    assert store_client.post("/api/records/applications", json={"title": "SWE", "organization": "Acme", "status": "applied"}).status_code == 201
    assert store_client.post("/api/records/mail-triage", json={"status": "Interview Scheduled", "evidence": ["sender says so"]}).status_code == 201
    # social drafts unlock only after a recorded selection/offer/win
    assert store_client.post("/api/records/social-drafts", json={"platform": "x", "content": "Excited!"}).status_code == 422
    assert store_client.post("/api/records/applications", json={"title": "SWE", "organization": "Acme", "status": "selected"}).status_code == 201
    assert store_client.post("/api/records/social-drafts", json={"platform": "x", "content": "Excited!"}).status_code == 201

    for path in ("resume-metadata", "diagnostic-attempts", "roadmap", "mail-triage", "social-drafts"):
        assert len(store_client.get(f"/api/records/{path}").json()) == 1
    assert len(store_client.get("/api/records/applications").json()) == 2  # applied + selected
