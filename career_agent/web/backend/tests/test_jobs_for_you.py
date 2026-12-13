"""Jobs-for-you tests: the endpoint is a pure read of persisted records —
reviewed profile skills/target roles order the opportunities the user already
saved. No resume paste, no provider call, nothing fetched or invented."""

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


def sign_in(client: TestClient, email: str, name: str = "Ada Lovelace") -> None:
    assert client.post("/api/auth/mock-sign-in", json={"name": name, "email": email}).status_code == 200


def review_profile(client: TestClient) -> None:
    draft = {
        "full_name": "Ada Lovelace",
        "location": "Bengaluru",
        "experience_level": "fresher",
        "goal": None,
        "work_mode": "Hybrid",
        "target_roles": ["Backend Engineer"],
        "target_companies": [],
        "preferred_locations": ["Bengaluru"],
        "education": [],
        "experience": [],
        "skills": ["Python", "SQL"],
        "projects": [],
        "certifications": [],
        "achievements": [],
        "links": [],
    }
    assert client.post("/api/profile/submit", json=draft).status_code == 200


def add_opportunity(client: TestClient, title: str, note: str = "", status: str = "open") -> None:
    body = {"title": title, "organization": "Acme", "kind": "job", "status": status, "note": note}
    assert client.post("/api/records/opportunities", json=body).status_code == 201


def test_for_you_requires_session(client):
    assert client.get("/api/jobs/for-you").status_code == 401


def test_for_you_ranks_saved_jobs_by_recorded_profile(client):
    sign_in(client, "ada@example.com")
    review_profile(client)
    add_opportunity(client, "Marketing Associate", note="Brand campaigns")
    add_opportunity(client, "Backend Engineer Intern", note="Python APIs and SQL")
    add_opportunity(client, "Backend Engineer Graduate", note="Python", status="closed")

    body = client.get("/api/jobs/for-you").json()
    assert body["basis"]["profile_reviewed"] is True
    assert body["basis"]["skills"] == ["Python", "SQL"]
    assert body["basis"]["target_roles"] == ["Backend Engineer"]
    titles = [job["title"] for job in body["jobs"]]
    # closed postings are gone; the profile-matching one ranks first and says why
    assert titles == ["Backend Engineer Intern", "Marketing Associate"]
    top = body["jobs"][0]
    assert top["matched_interests"] == ["Backend Engineer"]
    assert set(top["matched_skills"]) == {"Python", "SQL"}
    assert body["jobs"][1]["score"] == 0


def test_for_you_without_profile_or_jobs_is_calm_and_empty(client):
    sign_in(client, "ada@example.com")
    body = client.get("/api/jobs/for-you").json()
    assert body["basis"]["profile_reviewed"] is False
    assert body["basis"]["resume_on_file"] is False
    assert body["jobs"] == []
    assert body["suggestions"] == []
    assert "Only opportunities you saved" in body["note"]


def test_suggestions_come_from_the_completed_discovery_result(client):
    sign_in(client, "ada@example.com")
    review_profile(client)
    # a completed career-discovery session whose stored result the diagnostic
    # produced (mock mode here; model-generated in live mode)
    session = client.post("/api/diagnostic/sessions", json={"mode": "career_discovery"}).json()
    sid = session["id"]
    detail = session
    while detail["next_question"] is not None:
        q = detail["next_question"]
        detail = client.post(
            f"/api/diagnostic/sessions/{sid}/answers",
            json={"question_id": q["question_id"],
                  "answer": "I enjoy building Python APIs and SQL data tools for small teams."},
        ).json()
    completed = client.post(f"/api/diagnostic/sessions/{sid}/complete", json={"integrity_affirmed": True})
    assert completed.status_code == 200, completed.text

    body = client.get("/api/jobs/for-you").json()
    assert body["suggestions"], "expected ranked suggestions from the diagnostic"
    top = body["suggestions"][0]
    assert top["rank"] == 1 and top["session_id"] == sid
    assert top["skills_total"] == 2
    assert set(top["matched_skills"]) <= {"Python", "SQL"}
    assert 0 <= top["match_percent"] <= 100
