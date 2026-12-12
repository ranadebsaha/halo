"""Task 20 unified activity tests.

Covers the derived chronological history (diagnostics, practice attempts,
applications, saved events, roadmap items, tracked development actions, profile
reviews), the profile-update suggestions that only completed evidence can
justify, the reviewed-profile dedupe, dismissal/restore, cross-user isolation,
deletion coverage, and that the whole route is a pure read that never calls a
provider in live mode.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app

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


def sign_in(client: TestClient, email: str, name: str = "Ada Lovelace") -> None:
    assert client.post("/api/auth/mock-sign-in", json={"name": name, "email": email}).status_code == 200


def sample_draft(achievements: list[dict] | None = None) -> dict:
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
        "skills": ["Python", "SQL"],
        "projects": [],
        "certifications": [],
        "achievements": achievements or [],
        "links": [],
    }


def review_profile(client: TestClient, achievements: list[dict] | None = None) -> None:
    assert client.post("/api/profile/submit", json=sample_draft(achievements)).status_code == 200


def test_activity_requires_a_session(client):
    assert client.get("/api/activity").status_code == 401
    assert client.post("/api/activity/suggestions/action-cs50x-introduction/dismiss").status_code == 401
    assert client.delete("/api/activity/suggestions/action-cs50x-introduction/dismiss").status_code == 401


def test_empty_user_gets_an_empty_timeline_and_no_suggestions(client):
    sign_in(client, "ada@example.com")
    body = client.get("/api/activity").json()
    assert body["mock"] is True
    assert body["entries"] == []
    assert body["timeline_total"] == 0
    assert body["suggestions"] == []
    assert body["suggestions_dismissed"] == 0
    assert body["profile_reviewed_at"] is None
    assert "nothing is added to your record automatically" in body["suggestions_note"]


def test_timeline_aggregates_persisted_records_newest_first(client):
    sign_in(client, "ada@example.com")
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

    client.post(
        "/api/records/applications",
        json={"title": "Backend Intern", "organization": "Acme", "status": "applied"},
    )
    source = client.post(
        "/api/records/sources",
        json={"kind": "practice", "title": "DSA set", "url": "https://example.com/dsa", "note": ""},
    ).json()
    roadmap = client.post("/api/records/roadmap", json={"title": "Finish DSA set", "source_id": source["id"]}).json()
    client.patch(f"/api/records/roadmap/{roadmap['id']}", json={"done": True})
    client.post(
        "/api/records/events",
        json={"title": "Career fair", "start": "2027-01-10T09:00:00Z", "end": "2027-01-10T17:00:00Z"},
    )
    client.put("/api/development/actions/cs50x-introduction/engagement", json={"state": "completed"})

    body = client.get("/api/activity").json()
    kinds = {entry["kind"] for entry in body["entries"]}
    assert {"diagnostic", "application", "roadmap", "event", "learning", "profile"} <= kinds
    assert body["timeline_total"] == len(body["entries"])
    assert body["by_kind"]["diagnostic"] == 2  # started + completed
    # newest first, and every entry is renderable on its own
    occurred = [entry["occurred_at"] for entry in body["entries"]]
    assert occurred == sorted(occurred, reverse=True)
    for entry in body["entries"]:
        assert entry["id"] and entry["title"] and entry["kind_label"] and entry["href"]
        assert entry["detail"]
    # provenance is carried through from the stored record only
    completed = [entry for entry in body["entries"] if entry["id"].startswith("roadmap-")]
    assert any(entry["source_title"] == "DSA set" for entry in completed)
    assert any(entry["source_url"] == "https://example.com/dsa" for entry in completed)


def test_completed_evidence_creates_suggestions_that_never_edit_the_profile(client):
    sign_in(client, "ada@example.com")
    review_profile(client)
    client.put("/api/development/actions/cs50x-introduction/engagement", json={"state": "completed"})
    client.put("/api/development/actions/fastapi-tutorial/engagement", json={"state": "completed"})

    body = client.get("/api/activity").json()
    by_id = {suggestion["id"]: suggestion for suggestion in body["suggestions"]}
    course = by_id["action-cs50x-introduction"]
    assert course["field"] == "achievements"
    assert course["proposed_value"] == "CS50x: Introduction to Computer Science"  # verbatim, not invented
    assert course["evidence"] == "Completed in your tracked actions"
    assert course["source_url"].startswith("https://")
    assert "your decision" in course["reason"]
    project = by_id["action-fastapi-tutorial"]
    assert project["field"] == "projects"

    # nothing was written to the reviewed profile by browsing the timeline
    profile = client.get("/api/profile").json()
    assert profile["achievements"] == []
    assert profile["projects"] == []

    # a roadmap completion is suggested the same way
    source = client.post(
        "/api/records/sources", json={"kind": "other", "title": "S", "url": "https://example.com/s"}
    ).json()
    item = client.post("/api/records/roadmap", json={"title": "Ship a small API", "source_id": source["id"]}).json()
    client.patch(f"/api/records/roadmap/{item['id']}", json={"done": True})
    roadmap_suggestion = {s["id"]: s for s in client.get("/api/activity").json()["suggestions"]}[f"roadmap-{item['id']}"]
    assert roadmap_suggestion["field"] == "achievements"
    assert roadmap_suggestion["origin"] == "roadmap"
    assert roadmap_suggestion["proposed_value"] == "Ship a small API"


def test_a_value_already_in_the_reviewed_profile_is_not_suggested(client):
    sign_in(client, "ada@example.com")
    review_profile(client, achievements=[{"title": "  cs50x:   introduction to computer science "}])
    client.put("/api/development/actions/cs50x-introduction/engagement", json={"state": "completed"})
    body = client.get("/api/activity").json()
    assert body["suggestions"] == []


def test_unfinished_actions_are_never_suggested(client):
    sign_in(client, "ada@example.com")
    review_profile(client)
    client.put("/api/development/actions/cs50x-introduction/engagement", json={"state": "in_progress"})
    client.put("/api/development/actions/toastmasters-club-meeting/engagement", json={"state": "attending"})
    assert client.get("/api/activity").json()["suggestions"] == []

    # an attended event does count once it is attended
    client.put("/api/development/actions/toastmasters-club-meeting/engagement", json={"state": "attended"})
    suggestions = client.get("/api/activity").json()["suggestions"]
    assert [s["id"] for s in suggestions] == ["action-toastmasters-club-meeting"]


def test_dismiss_and_restore_a_suggestion(client):
    sign_in(client, "ada@example.com")
    review_profile(client)
    client.put("/api/development/actions/cs50x-introduction/engagement", json={"state": "completed"})

    assert client.post("/api/activity/suggestions/action-cs50x-introduction/dismiss").status_code == 201
    body = client.get("/api/activity").json()
    assert body["suggestions"] == []
    assert body["suggestions_dismissed"] == 1
    # dismissing twice is harmless, not a duplicate row
    assert client.post("/api/activity/suggestions/action-cs50x-introduction/dismiss").status_code == 201
    assert client.get("/api/activity").json()["suggestions_dismissed"] == 1

    assert client.delete("/api/activity/suggestions/action-cs50x-introduction/dismiss").status_code == 204
    assert len(client.get("/api/activity").json()["suggestions"]) == 1
    assert client.delete("/api/activity/suggestions/action-cs50x-introduction/dismiss").status_code == 404


def test_unknown_or_malformed_suggestion_ids_fail_loud(client):
    sign_in(client, "ada@example.com")
    review_profile(client)
    assert client.post("/api/activity/suggestions/not-a-real-suggestion/dismiss").status_code == 404
    assert client.post(f"/api/activity/suggestions/{'x' * 200}/dismiss").status_code == 422
    assert client.post("/api/activity/suggestions/%20/dismiss").status_code in {404, 422}


def test_activity_and_suggestions_are_cross_user_isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_MOCK", "true")
    monkeypatch.setenv("CAREER_AGENT_ENABLE_MOCK_AUTH", "true")
    monkeypatch.setenv("APP_SESSION_SECRET", SECRET)
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "shared.db"))
    a, b = TestClient(app), TestClient(app)

    sign_in(a, "ada@example.com")
    review_profile(a)
    a.put("/api/development/actions/cs50x-introduction/engagement", json={"state": "completed"})
    a.post("/api/activity/suggestions/action-cs50x-introduction/dismiss")

    sign_in(b, "bob@example.com")
    review_profile(b)
    bob = b.get("/api/activity").json()
    # bob's timeline holds only his own profile review, and his suggestion is not hidden by ada's dismissal
    assert [entry["kind"] for entry in bob["entries"]] == ["profile"]
    assert bob["suggestions"] == []
    b.put("/api/development/actions/cs50x-introduction/engagement", json={"state": "completed"})
    b_after = b.get("/api/activity").json()
    assert [s["id"] for s in b_after["suggestions"]] == ["action-cs50x-introduction"]
    assert b_after["suggestions_dismissed"] == 0
    # ada's dismissal still stands for ada
    assert a.get("/api/activity").json()["suggestions_dismissed"] == 1


def test_deletion_coverage_clears_activity_and_dismissals(client):
    sign_in(client, "ada@example.com")
    review_profile(client)
    client.put("/api/development/actions/cs50x-introduction/engagement", json={"state": "completed"})
    client.post("/api/activity/suggestions/action-cs50x-introduction/dismiss")

    deleted = client.request(
        "DELETE", "/api/profile/career", json={"confirmation": "DELETE MY CAREER PROFILE"}
    ).json()["deleted"]
    assert deleted.get("profile_suggestion_dismissals", 0) == 1
    body = client.get("/api/activity").json()
    assert body["entries"] == []
    assert body["suggestions"] == []
    assert body["suggestions_dismissed"] == 0

    review_profile(client)
    client.delete("/api/records/me")
    assert client.get("/api/activity").status_code == 401


def test_activity_is_a_pure_read_in_live_mode(live_client):
    sign_in(live_client, "ada@example.com")
    review_profile(live_client)
    response = live_client.get("/api/activity")
    assert response.status_code == 200
    body = response.json()
    assert body["mock"] is False
    assert [entry["kind"] for entry in body["entries"]] == ["profile"]
