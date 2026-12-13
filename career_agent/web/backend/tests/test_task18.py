"""Task 18 career-map tests: the /api/career-map state is derived server-side
from persisted evidence only — reviewed profile, confirmed goal, diagnostic
sessions/results, roadmap items, and activity records. Covers auth, empty
states, stage derivation, gap/recommendation attribution, the deterministic
next action, cross-user isolation, deletion coverage, and that the endpoint
never calls a provider (identical read in live mode)."""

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
    """Mock mode off with a sentinel endpoint: the career map is a pure read of
    persisted data, so it must work without ever contacting the provider."""
    monkeypatch.setenv("CAREER_AGENT_MOCK", "false")
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("CAREER_AGENT_ENABLE_MOCK_AUTH", "true")
    monkeypatch.setenv("APP_SESSION_SECRET", SECRET)
    monkeypatch.setenv("MODEL_BASE_URL", "http://sentinel.invalid")
    monkeypatch.setenv("MODEL_NAME", "sentinel-model")
    return TestClient(app, raise_server_exceptions=False)


def sign_in(client: TestClient, email: str, name: str = "Ada Lovelace") -> None:
    assert client.post("/api/auth/mock-sign-in", json={"name": name, "email": email}).status_code == 200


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
        "skills": ["Python", "SQL"],
        "projects": [],
        "certifications": [],
        "achievements": [],
        "links": [],
    }


def review_profile(client: TestClient) -> None:
    assert client.post("/api/profile/submit", json=sample_draft()).status_code == 200


def run_discovery_session(client: TestClient, confirm: bool = True) -> int:
    """Drive a completed career_discovery session and return its id."""
    session = client.post("/api/diagnostic/sessions", json={"mode": "career_discovery"}).json()
    sid = session["id"]
    detail = session
    while detail["next_question"] is not None:
        q = detail["next_question"]
        answer = "I enjoy writing code and building small software apps with data scripts."
        if q["question_id"] == "q_cd_4":
            answer = "I prefer hybrid work near Bengaluru."
        detail = client.post(
            f"/api/diagnostic/sessions/{sid}/answers",
            json={"question_id": q["question_id"], "answer": answer},
        ).json()
    client.post(f"/api/diagnostic/sessions/{sid}/complete", json={"integrity_affirmed": True})
    if confirm:
        paths = client.get(f"/api/diagnostic/sessions/{sid}").json()["result"]["career_paths"]
        client.post(
            f"/api/diagnostic/sessions/{sid}/confirm-goal",
            json={"path": paths[0]["family"], "confirmed": True},
        )
    return sid


def test_career_map_requires_session(client):
    assert client.get("/api/career-map").status_code == 401


def test_empty_user_gets_calm_empty_map(client):
    sign_in(client, "ada@example.com")
    career_map = client.get("/api/career-map").json()
    assert career_map["mock"] is True
    assert career_map["profile_reviewed"] is False
    assert career_map["goal"] is None
    assert career_map["current_stage"] == "profile"
    assert all(stage["done"] is False for stage in career_map["stages"])
    assert career_map["stages"][0]["current"] is True
    assert career_map["gaps"] == [] and career_map["actions"] == [] and career_map["recommendations"] == []
    assert career_map["next_action"]["href"] == "/onboarding"
    assert all(career_map["empty"].values())


def test_map_derives_from_reviewed_profile_and_goal(client):
    sign_in(client, "ada@example.com")
    review_profile(client)
    career_map = client.get("/api/career-map").json()
    assert career_map["profile_reviewed"] is True
    assert career_map["goal"] == {"value": "Become a backend engineer", "source": "profile"}
    assert career_map["current_stage"] == "diagnostic" or career_map["current_stage"] == "goal"
    # profile goal exists, no completed diagnostic yet -> next is the diagnostic
    assert career_map["next_action"]["href"] == "/resume"
    assert career_map["profile_summary"]["skills"] == ["Python", "SQL"]
    assert career_map["progress"]["note"].startswith("Checklist and activity counts only")


def test_confirmed_goal_gaps_recommendations_and_next_action(client):
    sign_in(client, "ada@example.com")
    review_profile(client)
    sid = run_discovery_session(client, confirm=True)
    # add a roadmap action with an owned source
    source = client.post(
        "/api/records/sources",
        json={"kind": "practice", "title": "DSA practice", "url": "https://example.com/dsa", "note": ""},
    ).json()
    client.post("/api/records/roadmap", json={"title": "Finish DSA set", "source_id": source["id"]})
    client.post("/api/records/applications", json={"title": "SWE role", "organization": "Acme", "status": "applied"})

    career_map = client.get("/api/career-map").json()
    # confirmed goal comes from the discovery session, not the profile goal
    assert career_map["goal"]["source"] == "confirmed_diagnostic"
    assert career_map["goal"]["value"] == career_map["recommendations"][0]["family"]
    assert career_map["recommendations"][0]["session_id"] == sid
    assert career_map["recommendations"][0]["confirmed"] is True
    # gaps are attributed to the session and only cover not-fully-evidenced dimensions
    assert career_map["gaps"], "expected at least one evidence gap"
    assert all(gap["session_id"] == sid for gap in career_map["gaps"])
    assert all(gap["level"] != "evidenced" for gap in career_map["gaps"])
    # actions carry the persisted provenance
    assert career_map["actions"][0]["source_title"] == "DSA practice"
    assert career_map["actions"][0]["done"] is False
    # stage: profile+goal+diagnostic done, plan done, activity done -> activity current? all done => activity
    assert career_map["current_stage"] == "activity"
    assert career_map["progress"]["roadmap_done"] == 0 and career_map["progress"]["roadmap_total"] == 1
    assert career_map["progress"]["applications_by_status"] == {"applied": 1}
    assert career_map["activity"]["applications"][0]["title"] == "SWE role"
    # first incomplete roadmap action is the next action
    assert career_map["next_action"]["href"] == "/roadmap"
    assert "Finish DSA set" in career_map["next_action"]["label"]
    assert career_map["empty"] == {"profile": False, "goal": False, "diagnostic": False, "roadmap": False, "activity": False}


def test_next_action_prefers_diagnostic_before_roadmap(client):
    sign_in(client, "ada@example.com")
    review_profile(client)
    source = client.post("/api/records/sources", json={"kind": "other", "title": "S", "url": "https://example.com/s"}).json()
    client.post("/api/records/roadmap", json={"title": "Do X", "source_id": source["id"]})
    career_map = client.get("/api/career-map").json()
    assert career_map["current_stage"] == "diagnostic"
    assert career_map["next_action"]["href"] == "/resume"


def test_next_action_after_goal_and_diagnostic_is_jobs_not_empty_activity(client):
    """The story order: after a confirmed goal and a completed diagnostic,
    the next step is the matched jobs and plan — never an empty tracker."""
    sign_in(client, "ada@example.com")
    review_profile(client)
    run_discovery_session(client, confirm=True)
    career_map = client.get("/api/career-map").json()
    assert career_map["next_action"]["href"] == "/jobs"
    assert "jobs matched" in career_map["next_action"]["label"].lower()


def test_career_map_is_cross_user_isolated(client, tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "shared.db"))
    a = TestClient(app)
    b = TestClient(app)
    sign_in(a, "ada@example.com")
    review_profile(a)
    run_discovery_session(a)
    sign_in(b, "bob@example.com")
    career_map_b = b.get("/api/career-map").json()
    assert career_map_b["profile_reviewed"] is False
    assert career_map_b["diagnostics"] == []
    assert career_map_b["goal"] is None
    career_map_a = a.get("/api/career-map").json()
    assert len(career_map_a["diagnostics"]) == 1


def test_deletion_coverage_resets_the_map(client, tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "test.db"))
    sign_in(client, "ada@example.com")
    review_profile(client)
    run_discovery_session(client)
    # career-profile deletion wipes profile, sessions, and derived goal
    deleted = client.request("DELETE", "/api/profile/career", json={"confirmation": "DELETE MY CAREER PROFILE"}).json()["deleted"]
    assert deleted.get("diagnostic_sessions", 0) >= 1
    career_map = client.get("/api/career-map").json()
    assert career_map["profile_reviewed"] is False
    assert career_map["goal"] is None
    assert career_map["diagnostics"] == []
    assert career_map["next_action"]["href"] == "/onboarding"
    # full account deletion removes the user entirely
    review_profile(client)
    run_discovery_session(client)
    client.delete("/api/records/me")
    assert client.get("/api/career-map").status_code == 401


def test_career_map_is_a_pure_read_in_live_mode(live_client):
    """The map is derived from persisted records; live mode must not call the
    sentinel provider and still returns the same derivation with mock=false."""
    sign_in(live_client, "ada@example.com")
    review_profile(live_client)
    career_map = live_client.get("/api/career-map")
    assert career_map.status_code == 200
    body = career_map.json()
    assert body["mock"] is False
    assert body["profile_reviewed"] is True
