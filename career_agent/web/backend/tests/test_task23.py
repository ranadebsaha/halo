"""Task 23 calendar workspace tests.

Covers the authenticated month/agenda/learning-plan/history read: only recorded
dates are used (no invented deadlines), month navigation and the grid are
correct, past/upcoming split against a fixed clock, unreadable stored start
times are reported rather than guessed, cross-user isolation, the 422 on an
impossible month, and that the whole route is a provider-free read in live mode.
"""

import calendar as calendar_module
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.calendar_workspace import parse_month
from app.services.calendar_workspace import _month_grid as month_grid

SECRET = "test-secret-0123456789abcdef0123456789"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_MOCK", "true")
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("CAREER_AGENT_ENABLE_MOCK_AUTH", "true")
    monkeypatch.setenv("APP_SESSION_SECRET", SECRET)
    for var in ("MODEL_BASE_URL", "MODEL_NAME", "MODEL_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    return TestClient(app)


@pytest.fixture()
def live_client(tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_MOCK", "false")
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("CAREER_AGENT_ENABLE_MOCK_AUTH", "true")
    monkeypatch.setenv("APP_SESSION_SECRET", SECRET)
    monkeypatch.setenv("MODEL_BASE_URL", "http://sentinel.invalid")
    monkeypatch.setenv("MODEL_NAME", "sentinel-model")
    return TestClient(app, raise_server_exceptions=False)


def sign_in(client: TestClient, email: str = "ada@example.com") -> None:
    assert client.post("/api/auth/mock-sign-in", json={"name": "Ada Lovelace", "email": email}).status_code == 200


def sample_draft() -> dict:
    return {
        "full_name": "Ada Lovelace",
        "location": "Bengaluru",
        "experience_level": "fresher",
        "goal": "Become a backend engineer",
        "work_mode": "Hybrid",
        "target_roles": ["Backend Engineer"],
        "target_companies": [],
        "preferred_locations": ["Bengaluru"],
        "education": [{"institution": "Example University", "degree": "B.Tech", "branch": "CSE"}],
        "experience": [],
        "skills": ["Python"],
        "projects": [],
        "certifications": [],
        "achievements": [],
        "links": [],
    }


def review_profile(client: TestClient) -> None:
    assert client.post("/api/profile/submit", json=sample_draft()).status_code == 200


def add_event(client: TestClient, title: str, start: str, end: str, **extra) -> dict:
    body = {"title": title, "start": start, "end": end, **extra}
    response = client.post("/api/records/events", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def test_calendar_workspace_requires_a_session(client):
    assert client.get("/api/calendar/workspace").status_code == 401


def test_empty_workspace_still_returns_a_usable_month(client):
    sign_in(client)
    body = client.get("/api/calendar/workspace", params={"month": "2026-12"}).json()
    assert body["mock"] is True
    assert body["month"]["value"] == "2026-12"
    assert body["month"]["label"] == "December 2026"
    assert body["month"]["previous"] == "2026-11"
    assert body["month"]["next"] == "2027-01"
    assert body["month"]["days_in_month"] == 31
    assert len(body["month"]["grid"]) == 42
    # December 2026 starts on a Tuesday, so Monday 30 November pads the first cell
    assert body["month"]["grid"][0] == {"date": "2026-11-30", "day": 30, "in_month": False}
    assert body["month"]["grid"][1] == {"date": "2026-12-01", "day": 1, "in_month": True}
    assert sum(1 for cell in body["month"]["grid"] if cell["in_month"]) == 31
    assert body["events_in_month"] == []
    assert body["agenda"] == []
    assert body["learning_plans"] == []
    assert body["history"] == []
    assert body["counts"]["events_total"] == 0
    # honest notes: recorded dates only, no sync
    assert "recorded date" in body["notes"]["dates"].lower()
    assert "deadline" in body["notes"]["dates"].lower()
    assert "not connected" in body["notes"]["sync"]


def test_month_grid_starts_on_monday_for_every_month():
    for month in ("2026-01", "2026-02", "2026-03", "2027-02", "2028-02"):
        year, number = parse_month(month)
        cells = month_grid(year, number)
        assert len(cells) == 42
        assert datetime.fromisoformat(cells[0]["date"]).weekday() == 0, "the grid must start on a Monday"
        assert sum(1 for cell in cells if cell["in_month"]) == calendar_module.monthrange(year, number)[1]


def test_events_land_in_their_month_and_agenda_is_chronological(client):
    sign_in(client)
    add_event(client, "Info session", "2026-12-12T17:00", "2026-12-12T18:00")
    add_event(client, "Hackathon", "2026-12-04T09:00", "2026-12-05T18:00")
    add_event(client, "Next year fair", "2027-01-10T09:00", "2027-01-10T17:00")

    december = client.get("/api/calendar/workspace", params={"month": "2026-12"}).json()
    assert [event["title"] for event in december["events_in_month"]] == ["Hackathon", "Info session"]
    assert december["events_in_month"][0]["day"] == "2026-12-04"
    assert december["counts"]["events_in_month"] == 2
    assert december["months"][:2] == ["2027-01", "2026-12"]

    january = client.get("/api/calendar/workspace", params={"month": "2027-01"}).json()
    assert [event["title"] for event in january["events_in_month"]] == ["Next year fair"]
    # agenda spans months, is chronological, and holds only events still ahead
    assert [event["title"] for event in january["agenda"]] == ["Info session", "Next year fair"]
    # an event already held is history, never agenda
    assert "Hackathon" not in [event["title"] for event in january["agenda"]]


def test_past_and_upcoming_split_against_a_fixed_clock(client):
    sign_in(client)
    add_event(client, "Past fair", "2026-12-01T09:00", "2026-12-01T17:00")
    add_event(client, "Future fair", "2026-12-20T09:00", "2026-12-20T17:00")

    body = client.get("/api/calendar/workspace", params={"month": "2026-12"}).json()
    now = datetime.now(timezone.utc)
    upcoming_titles = [event["title"] for event in body["agenda"]]
    history_titles = [entry["title"] for entry in body["history"]]
    if now < datetime(2026, 12, 20, tzinfo=timezone.utc):
        assert "Future fair" in upcoming_titles
        assert "Past fair" in history_titles
    # every history entry is renderable and carries a recorded timestamp
    for entry in body["history"]:
        assert entry["occurred_at"] and entry["title"] and entry["detail"] and entry["kind"]


def test_learning_plans_are_only_undated_open_work(client):
    sign_in(client)
    review_profile(client)
    source = client.post(
        "/api/records/sources", json={"kind": "practice", "title": "DSA set", "url": "https://example.com/dsa"}
    ).json()
    roadmap = client.post("/api/records/roadmap", json={"title": "Finish DSA set", "source_id": source["id"]}).json()
    client.put("/api/development/actions/cs50x-introduction/engagement", json={"state": "in_progress"})

    body = client.get("/api/calendar/workspace", params={"month": "2026-12"}).json()
    plans = {plan["title"]: plan for plan in body["learning_plans"]}
    assert set(plans) == {"Finish DSA set", "CS50x: Introduction to Computer Science"}
    for plan in plans.values():
        # no invented deadline: the field is null and the note says so
        assert plan["due"] is None
        assert plan["note"] == "No due date recorded."
        assert plan["href"] in {"/roadmap", "/actions"}
    assert plans["Finish DSA set"]["source_url"] == "https://example.com/dsa"

    # completed work moves from plans to history, never both
    client.patch(f"/api/records/roadmap/{roadmap['id']}", json={"done": True})
    after = client.get("/api/calendar/workspace", params={"month": "2026-12"}).json()
    assert [plan["title"] for plan in after["learning_plans"]] == ["CS50x: Introduction to Computer Science"]
    completions = [entry for entry in after["history"] if entry["kind"] == "roadmap_completion"]
    assert [entry["title"] for entry in completions] == ["Finish DSA set"]


def test_history_collects_recorded_completions(client):
    sign_in(client)
    review_profile(client)
    session = client.post("/api/diagnostic/sessions", json={"mode": "career_discovery"}).json()
    sid = session["id"]
    detail = session
    while detail["next_question"] is not None:
        question = detail["next_question"]
        detail = client.post(
            f"/api/diagnostic/sessions/{sid}/answers",
            json={"question_id": question["question_id"], "answer": "I build small data scripts and apps."},
        ).json()
    client.post(f"/api/diagnostic/sessions/{sid}/complete", json={"integrity_affirmed": True})
    client.put("/api/development/actions/toastmasters-club-meeting/engagement", json={"state": "attended"})

    history = client.get("/api/calendar/workspace", params={"month": "2026-12"}).json()["history"]
    kinds = {entry["kind"] for entry in history}
    assert {"diagnostic_completion", "action_completion"} <= kinds
    attended = next(entry for entry in history if entry["kind"] == "action_completion")
    assert attended["title"] == "Attend a Toastmasters club meeting"
    assert "Attended" in attended["detail"]
    # newest first
    occurred = [entry["occurred_at"] for entry in history]
    assert occurred == sorted(occurred, reverse=True)


def test_unreadable_event_start_is_reported_not_guessed(client):
    sign_in(client)
    add_event(client, "Vague meetup", "sometime in spring", "later")
    body = client.get("/api/calendar/workspace", params={"month": "2026-12"}).json()
    assert body["events_in_month"] == []
    assert [entry["title"] for entry in body["unscheduled"]] == ["Vague meetup"]
    assert "could not be read" in body["unscheduled"][0]["note"]
    assert body["counts"]["unscheduled"] == 1


def test_impossible_months_fail_loud(client):
    sign_in(client)
    assert client.get("/api/calendar/workspace", params={"month": "2026-13"}).status_code == 422
    assert client.get("/api/calendar/workspace", params={"month": "December"}).status_code == 422
    assert client.get("/api/calendar/workspace", params={"month": "2026-1"}).status_code == 422
    assert client.get("/api/calendar/workspace", params={"month": "0001-01"}).status_code == 422
    with pytest.raises(ValueError):
        parse_month("1969-12")


def test_workspace_is_cross_user_isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_MOCK", "true")
    monkeypatch.setenv("CAREER_AGENT_ENABLE_MOCK_AUTH", "true")
    monkeypatch.setenv("APP_SESSION_SECRET", SECRET)
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "shared.db"))
    a, b = TestClient(app), TestClient(app)
    sign_in(a, "ada@example.com")
    add_event(a, "Ada only", "2026-12-12T10:00", "2026-12-12T11:00")
    sign_in(b, "bob@example.com")
    bob = b.get("/api/calendar/workspace", params={"month": "2026-12"}).json()
    assert bob["events_in_month"] == []
    assert bob["counts"]["events_total"] == 0
    ada = a.get("/api/calendar/workspace", params={"month": "2026-12"}).json()
    assert [event["title"] for event in ada["events_in_month"]] == ["Ada only"]


def test_deletion_coverage_clears_the_calendar(client):
    sign_in(client)
    add_event(client, "Career fair", "2026-12-12T10:00", "2026-12-12T11:00")
    client.request("DELETE", "/api/profile/career", json={"confirmation": "DELETE MY CAREER PROFILE"})
    body = client.get("/api/calendar/workspace", params={"month": "2026-12"}).json()
    assert body["events_in_month"] == [] and body["history"] == []


def test_workspace_is_a_pure_read_in_live_mode(live_client):
    sign_in(live_client)
    add_event(live_client, "Live-mode fair", "2026-12-14T10:00", "2026-12-14T11:00")
    response = live_client.get("/api/calendar/workspace", params={"month": "2026-12"})
    assert response.status_code == 200
    body = response.json()
    assert body["mock"] is False
    assert [event["title"] for event in body["events_in_month"]] == ["Live-mode fair"]
