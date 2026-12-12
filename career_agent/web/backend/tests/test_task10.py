"""Task 10 workflow tools: calendar event editor echo, deterministic mail triage
with the 48-hour checklist on actionable statuses only, the application tracker
(status PATCH), event records with provenance, and the server-enforced rule that
social drafts require a recorded selection/offer/win. All user-scoped."""

import pytest
from fastapi.testclient import TestClient

from app.main import app

EVENT = {
    "title": "Hackathon — Team Check-in",
    "start": "2026-12-13T09:00:00+05:30",
    "end": "2026-12-13T10:00:00+05:30",
    "location": "Innovation Lab",
    "reminder_minutes": 60,
    "url": "https://example.invalid/hackathon",
    "notes": "Bring laptop.",
}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_MOCK", "true")
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("CAREER_AGENT_ENABLE_MOCK_AUTH", "true")
    monkeypatch.setenv("APP_SESSION_SECRET", "test-secret-0123456789abcdef0123456789")
    for var in ("MODEL_BASE_URL", "MODEL_NAME", "MODEL_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    return TestClient(app)


def sign_in(client: TestClient, email: str, name: str) -> None:
    assert client.post("/api/auth/mock-sign-in", json={"name": name, "email": email}).status_code == 200


@pytest.fixture()
def signed_client(client):
    """The same client with a session: model routes require one (Task 24)."""
    sign_in(client, "task10-routes@example.com", "Task Ten Routes")
    return client


# --- calendar editor: mock echoes the validated event; .ics stays validated ---


def test_calendar_mock_echoes_entered_event(signed_client):
    response = signed_client.post("/api/calendar", json={"event": EVENT, "source_context": "ctx"})
    assert response.status_code == 200
    body = response.json()
    assert body["mock"] is True
    assert body["event"] == EVENT
    assert "title=Hackathon" in body["ics_url"].replace("+", " ") or "title=" in body["ics_url"]


def test_calendar_ics_still_validated(signed_client):
    bad = {**EVENT, "reminder_minutes": -1}
    assert signed_client.post("/api/calendar", json={"event": bad, "source_context": "ctx"}).status_code == 422
    assert signed_client.get("/api/calendar/ics", params={"title": "x"}).status_code == 422
    ok = signed_client.get("/api/calendar/ics", params=EVENT)
    assert ok.status_code == 200
    assert "SUMMARY:Hackathon" in ok.text and "TRIGGER:-PT60M" in ok.text


# --- mail triage: deterministic classification, checklist only when actionable ---


@pytest.mark.parametrize(
    "message,expected_status,has_checklist",
    [
        ("Your interview is scheduled for Dec 12 at 10:00 IST.", "Interview Scheduled", True),
        ("Please complete the coding test within 48 hours.", "Coding Test", True),
        ("You have been shortlisted for the next round.", "Shortlisted", True),
        ("Congratulations! You have been selected for the program.", "Selected/Offer/Winner", False),
        ("We regret to inform you that your application was rejected.", "Rejected", False),
        ("We received your application and will review it.", "Applied", False),
    ],
)
def test_mail_triage_classification_and_checklist(signed_client, message, expected_status, has_checklist):
    response = signed_client.post("/api/mail/triage", json={"message": message, "source_context": "ctx"})
    assert response.status_code == 200
    body = response.json()
    assert body["mock"] is True
    assert body["status"] == expected_status
    assert body["evidence"]
    if has_checklist:
        assert body["checklist_48h"], "actionable statuses must carry the 48-hour checklist"
    else:
        assert body["checklist_48h"] is None


def test_mail_triage_records_are_user_scoped(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    saved = client.post(
        "/api/records/mail-triage",
        json={"status": "Interview Scheduled", "evidence": ["message contains 'interview'"], "message_ref": "Acme mail"},
    )
    assert saved.status_code == 201
    listed = client.get("/api/records/mail-triage").json()
    assert len(listed) == 1 and listed[0]["message_ref"] == "Acme mail"
    assert listed[0]["evidence"] == ["message contains 'interview'"]
    assert client.delete(f"/api/records/mail-triage/{saved.json()['id']}").status_code == 204
    assert client.get("/api/records/mail-triage").json() == []


# --- events (goal-aligned, source-provenance) ---


def test_event_records_carry_source_provenance_and_are_scoped(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    source = client.post(
        "/api/records/sources", json={"kind": "event", "title": "Hackathon page", "url": "https://example.invalid/h"}
    ).json()
    event_body = {k: v for k, v in EVENT.items() if k != "notes"}
    event = client.post("/api/records/events", json={**event_body, "source_id": source["id"]})
    assert event.status_code == 201
    listed = client.get("/api/records/events").json()
    assert listed[0]["source_title"] == "Hackathon page"
    assert listed[0]["source_url"] == "https://example.invalid/h"
    # referencing someone else's / nonexistent source is rejected
    assert client.post("/api/records/events", json={**event_body, "source_id": 999}).status_code == 422


# --- application tracker: create, status PATCH, scoping ---


def test_application_tracker_status_updates(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    app = client.post(
        "/api/records/applications",
        json={"title": "SWE", "organization": "Acme", "status": "applied", "url": "https://acme.example/jobs/swe", "date": "2026-12-06"},
    )
    assert app.status_code == 201
    record_id = app.json()["id"]

    moved = client.patch(f"/api/records/applications/{record_id}", json={"status": "interview"})
    assert moved.status_code == 200 and moved.json()["status"] == "interview"
    assert client.get("/api/records/applications").json()[0]["status"] == "interview"

    # invalid status / extra fields / unknown id
    assert client.patch(f"/api/records/applications/{record_id}", json={"status": "hired"}).status_code == 422
    assert client.patch(f"/api/records/applications/{record_id}", json={"status": "applied", "user_id": 2}).status_code == 422
    assert client.patch("/api/records/applications/999", json={"status": "applied"}).status_code == 404


def test_applications_are_cross_user_isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_MOCK", "true")
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "shared.db"))
    monkeypatch.setenv("CAREER_AGENT_ENABLE_MOCK_AUTH", "true")
    monkeypatch.setenv("APP_SESSION_SECRET", "test-secret-0123456789abcdef0123456789")
    client_a, client_b = TestClient(app), TestClient(app)
    sign_in(client_a, "ada@example.com", "Ada Lovelace")
    sign_in(client_b, "bob@example.com", "Bob Stone")
    record = client_a.post("/api/records/applications", json={"title": "SWE", "organization": "Acme", "status": "applied"}).json()
    assert client_b.get("/api/records/applications").json() == []
    assert client_b.patch(f"/api/records/applications/{record['id']}", json={"status": "selected"}).status_code == 404
    assert client_b.delete(f"/api/records/applications/{record['id']}").status_code == 404
    assert client_a.get("/api/records/applications").json()[0]["status"] == "applied"


# --- social drafts: only after a recorded selection/offer/win ---


def test_social_drafts_require_recorded_selection(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    # nothing recorded -> refused
    response = client.post("/api/records/social-drafts", json={"platform": "linkedin", "content": "Excited!"})
    assert response.status_code == 422
    assert "selection" in response.json()["detail"].lower()

    # an interview is not a selection
    client.post("/api/records/mail-triage", json={"status": "Interview Scheduled", "evidence": ["x"]})
    assert client.post("/api/records/social-drafts", json={"platform": "x", "content": "Soon"}).status_code == 422

    # a selected application unlocks drafts
    client.post("/api/records/applications", json={"title": "SWE", "organization": "Acme", "status": "selected"})
    for platform in ("linkedin", "x"):
        saved = client.post("/api/records/social-drafts", json={"platform": platform, "content": f"Draft for {platform}"})
        assert saved.status_code == 201
    drafts = client.get("/api/records/social-drafts").json()
    assert {d["platform"] for d in drafts} == {"linkedin", "x"}


def test_selection_in_one_user_does_not_unlock_another(tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_MOCK", "true")
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "shared.db"))
    monkeypatch.setenv("CAREER_AGENT_ENABLE_MOCK_AUTH", "true")
    monkeypatch.setenv("APP_SESSION_SECRET", "test-secret-0123456789abcdef0123456789")
    client_a, client_b = TestClient(app), TestClient(app)
    sign_in(client_a, "ada@example.com", "Ada Lovelace")
    sign_in(client_b, "bob@example.com", "Bob Stone")
    client_a.post("/api/records/mail-triage", json={"status": "Selected/Offer/Winner", "evidence": ["offer mail"]})
    # A's selection record unlocks A via mail triage...
    assert client_a.post("/api/records/social-drafts", json={"platform": "x", "content": "Won!"}).status_code == 201
    # ...but never B's drafts.
    assert client_b.post("/api/records/social-drafts", json={"platform": "x", "content": "Fake win"}).status_code == 422
    assert client_b.get("/api/records/social-drafts").json() == []


def test_records_routes_require_auth(client):
    assert client.get("/api/records/applications").status_code == 401
    assert client.patch("/api/records/applications/1", json={"status": "applied"}).status_code == 401
    assert client.get("/api/records/events").status_code == 401
    assert client.get("/api/records/mail-triage").status_code == 401
    assert client.post("/api/records/social-drafts", json={"platform": "x", "content": "hi"}).status_code == 401
