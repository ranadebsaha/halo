"""Job discovery tests: the search provider is stubbed at the httpx seam.
Real postings only — provenance gate, match scoring, no invented jobs, and a
clear 503 without a configured key."""

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app

SECRET = "test-secret-0123456789abcdef0123456789"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_MOCK", "false")
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("CAREER_AGENT_ENABLE_MOCK_AUTH", "true")
    monkeypatch.setenv("APP_SESSION_SECRET", SECRET)
    monkeypatch.setenv("MODEL_BASE_URL", "http://model.test")
    monkeypatch.setenv("MODEL_NAME", "test-model")
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    return TestClient(app, raise_server_exceptions=False)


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


class _FakeResponse:
    def __init__(self, results):
        self._results = results

    def raise_for_status(self):
        return None

    def json(self):
        return {"results": self._results}


RESULTS = [
    {
        "title": "Graduate Backend Engineer — Acme Careers",
        "url": "https://acme.example/careers/backend-engineer",
        "content": "We need Python, SQL and Docker for our API team.",
    },
    {
        "title": "Backend Engineer (Python) — JobBoard",
        "url": "https://indeed.example/viewjob?jk=1",
        "content": "Python role with Kubernetes and AWS.",
    },
    {
        "title": "Reposted vacancy mirror",
        "url": "https://freshershunt.in/backend-job",
        "content": "Python SQL opening, apply now.",
    },
    {
        "title": "Insecure listing",
        "url": "http://jobs.example/backend",
        "content": "Python opening.",
    },
    {
        "title": "Jobs in Bengaluru: 1317 Latest Job Vacancies",
        "url": "https://foundit.in/jobs-in-bengaluru",
        "content": "Python SQL Java jobs and many more listings.",
    },
    {
        "title": "Full stack java developer program with 100% JOB assistance in Bardhaman",
        "url": "https://facebook.example/groups/post/1",
        "content": "Python course with job assistance, call now.",
    },
    {
        "title": "Expired Backend Engineer at OldCo",
        "url": "https://oldco.example/careers/backend-engineer-role",
        "content": "Expired Posted: 29 Mar. Python SQL role.",
    },
]


def test_discover_requires_session(client):
    assert client.post("/api/jobs/discover", json={}).status_code == 401


def test_discover_without_key_fails_clearly_and_invents_nothing(client):
    sign_in(client, "ada@example.com")
    review_profile(client)
    response = client.post("/api/jobs/discover", json={"role": "Backend Engineer"})
    assert response.status_code == 503
    assert "TAVILY_API_KEY" in response.json()["detail"]


def test_discover_returns_real_ranked_postings(client, monkeypatch):
    monkeypatch.setenv("TAVILY_API_KEY", "test-key")
    captured = {}

    def fake_post(url, headers=None, json=None, timeout=None):
        captured.update(url=url, json=json or {})
        assert headers and headers.get("Authorization") == "Bearer test-key"
        return _FakeResponse(RESULTS)

    monkeypatch.setattr(httpx, "post", fake_post)
    sign_in(client, "ada@example.com")
    review_profile(client)
    response = client.post("/api/jobs/discover", json={"role": "Backend Engineer"})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["provider"] == "tavily"
    urls = [job["url"] for job in body["jobs"]]
    # repost aggregator and non-HTTPS results are gated out
    assert not any("freshershunt" in url for url in urls)
    assert all(url.startswith("https://") for url in urls)
    # listing pages, social/course posts, and expired notices are not postings
    assert not any("foundit" in url or "facebook" in url or "oldco" in url for url in urls)
    assert len(body["jobs"]) == 2
    top = body["jobs"][0]
    assert top["source_kind"] == "official"  # official career page ranks first
    assert top["organization"] == "Acme"
    assert top["apply_kind"] == "company_career_page"
    assert "company career page" in top["apply_label"]
    assert "Python" in top["matched_skills"] and "SQL" in top["matched_skills"]
    assert "docker" in top["missing_skills"]
    assert top["match_percent"] == 50  # Python + SQL of Python, SQL, Docker, API named
