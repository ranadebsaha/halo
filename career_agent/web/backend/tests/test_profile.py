"""Task 15 reviewed-profile API: strict schemas, user scoping, atomic replace,
migration backfill of legacy profile/targets, onboarding completion on submit,
and the no-forged-provenance / no-resume-bytes trust boundary."""

import json
import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.db.migrations import MIGRATIONS
from app.main import app
from app.services.onboarding import ONBOARDING_STEPS, ONBOARDING_VERSION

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


def sign_in(client: TestClient, email: str, name: str) -> None:
    response = client.post("/api/auth/mock-sign-in", json={"name": name, "email": email})
    assert response.status_code == 200


def sample_draft() -> dict:
    return {
        "full_name": "Ada Lovelace",
        "location": "Bengaluru",
        "experience_level": "fresher",
        "goal": "Become a backend engineer",
        "work_mode": "Hybrid",
        "target_roles": ["Backend Engineer", "Software Engineer"],
        "target_companies": ["Acme Corp"],
        "preferred_locations": ["Bengaluru", "Hyderabad", "Anywhere in India"],
        "education": [
            {"institution": "Example University", "degree": "B.Tech", "branch": "CSE", "start_year": "2022", "end_year": "2026", "grade": "8.5 CGPA"},
            {"institution": "Example College", "degree": "HSC"},
        ],
        "experience": [],
        "skills": ["Python", "SQL", "Git"],
        "projects": [
            {"title": "Portfolio site", "description": "Personal site", "technologies": "React", "url": "https://example.com/portfolio"}
        ],
        "certifications": [{"title": "AWS Cloud Practitioner", "issuer": "Amazon", "issue_date": "2025-03", "url": "https://example.com/cert"}],
        "achievements": [{"title": "Hackathon winner", "description": "First place", "date": "2025-01", "url": None}],
    }


def test_profile_endpoints_require_session(client):
    assert client.get("/api/profile").status_code == 401
    assert client.get("/api/profile/draft").status_code == 401
    assert client.put("/api/profile/draft", json=sample_draft()).status_code == 401
    assert client.post("/api/profile/submit", json=sample_draft()).status_code == 401


def test_submit_persists_all_sections_and_completes_onboarding(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    response = client.post("/api/profile/submit", json=sample_draft())
    assert response.status_code == 200
    profile = response.json()
    assert profile["full_name"] == "Ada Lovelace"
    assert profile["experience_level"] == "fresher"
    assert profile["work_mode"] == "Hybrid"
    assert profile["target_roles"] == ["Backend Engineer", "Software Engineer"]
    assert profile["target_companies"] == ["Acme Corp"]
    assert [loc["value"] for loc in profile["preferred_locations"]] == ["Bengaluru", "Hyderabad", "Anywhere in India"]
    assert all(loc["provenance"] == "manual" for loc in profile["preferred_locations"])
    assert [e["institution"] for e in profile["education"]] == ["Example University", "Example College"]
    assert profile["education"][0]["provenance"] == "manual"
    assert profile["experience"] == []
    assert [s["value"] for s in profile["skills"]] == ["Python", "SQL", "Git"]
    assert profile["projects"][0]["url"] == "https://example.com/portfolio"
    assert profile["certifications"][0]["issuer"] == "Amazon"
    assert profile["achievements"][0]["title"] == "Hackathon winner"
    assert profile["reviewed_at"]
    # Final submit marks the current onboarding version completed server-side.
    state = client.get("/api/onboarding/state").json()
    assert state["status"] == "completed"
    assert state["version"] == ONBOARDING_VERSION


def test_draft_roundtrip_and_replace(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    assert client.get("/api/profile/draft").json()["draft"] is None
    draft = sample_draft()
    saved = client.put("/api/profile/draft", json=draft).json()
    assert saved["draft"]["full_name"] == "Ada Lovelace"
    draft["skills"] = ["Python", "Django"]
    client.put("/api/profile/draft", json=draft)
    assert client.get("/api/profile/draft").json()["draft"]["skills"] == ["Python", "Django"]


def test_strict_schema_rejects_user_id_extra_and_forged_provenance(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    body = {**sample_draft(), "user_id": 2}
    assert client.post("/api/profile/submit", json=body).status_code == 422
    assert client.put("/api/profile/draft", json=body).status_code == 422
    forged = {**sample_draft(), "provenance": "resume-extracted"}
    assert client.post("/api/profile/submit", json=forged).status_code == 422
    forged_entry = sample_draft()
    forged_entry["education"] = [{**forged_entry["education"][0], "provenance": "resume-extracted"}]
    assert client.post("/api/profile/submit", json=forged_entry).status_code == 422


def test_validation_rules(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    # More than five preferred locations.
    too_many = {**sample_draft(), "preferred_locations": ["A", "B", "C", "D", "E", "F"]}
    assert client.post("/api/profile/submit", json=too_many).status_code == 422
    # Normalized duplicates ("Bengaluru" twice, different case/whitespace).
    dupes = {**sample_draft(), "preferred_locations": ["Bengaluru", " bengaluru  "]}
    assert client.post("/api/profile/submit", json=dupes).status_code == 422
    dup_skills = {**sample_draft(), "skills": ["Python", "python"]}
    assert client.post("/api/profile/submit", json=dup_skills).status_code == 422
    # Non-HTTPS / malformed URLs are rejected everywhere.
    for section, entry in (
        ("projects", {"title": "P", "url": "http://example.com"}),
        ("projects", {"title": "P", "url": "example.com"}),
        ("certifications", {"title": "C", "url": "ftp://example.com"}),
        ("achievements", {"title": "A", "url": "https://"}),
    ):
        body = {**sample_draft(), section: [entry]}
        assert client.post("/api/profile/submit", json=body).status_code == 422, section
    # Blank strings rejected.
    blank = {**sample_draft(), "skills": ["  "]}
    assert client.post("/api/profile/submit", json=blank).status_code == 422
    # Bad year format.
    bad_year = sample_draft()
    bad_year["education"] = [{"institution": "X", "start_year": "20"}]
    assert client.post("/api/profile/submit", json=bad_year).status_code == 422
    # Invalid enum values.
    assert client.post("/api/profile/submit", json={**sample_draft(), "work_mode": "Anywhere"}).status_code == 422
    assert client.post("/api/profile/submit", json={**sample_draft(), "experience_level": "pro"}).status_code == 422


def test_fresher_without_experience_is_valid(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    draft = {**sample_draft(), "experience_level": "fresher", "experience": []}
    assert client.post("/api/profile/submit", json=draft).status_code == 200


def test_submit_replaces_without_duplicating(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    client.post("/api/profile/submit", json=sample_draft())
    updated = sample_draft()
    updated["skills"] = ["Rust"]
    updated["education"] = [{"institution": "New University", "degree": "M.Tech"}]
    updated["target_roles"] = ["Data Engineer"]
    response = client.post("/api/profile/submit", json=updated)
    assert response.status_code == 200
    profile = response.json()
    assert [s["value"] for s in profile["skills"]] == ["Rust"]
    assert [e["institution"] for e in profile["education"]] == ["New University"]
    assert profile["target_roles"] == ["Data Engineer"]
    assert profile["reviewed_at"]


def test_cross_user_isolation(tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_MOCK", "true")
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "shared.db"))
    monkeypatch.setenv("CAREER_AGENT_ENABLE_MOCK_AUTH", "true")
    monkeypatch.setenv("APP_SESSION_SECRET", SECRET)
    client_a = TestClient(app)
    client_b = TestClient(app)
    sign_in(client_a, "ada@example.com", "Ada Lovelace")
    sign_in(client_b, "bob@example.com", "Bob Stone")

    client_a.post("/api/profile/submit", json=sample_draft())
    client_b.put("/api/profile/draft", json={**sample_draft(), "full_name": "Bob Stone"})

    a = client_a.get("/api/profile").json()
    b = client_b.get("/api/profile").json()
    assert a["full_name"] == "Ada Lovelace"
    assert [s["value"] for s in a["skills"]] == ["Python", "SQL", "Git"]
    # B has no reviewed profile yet and cannot see A's sections.
    assert b["full_name"] is None
    assert b["skills"] == []
    assert b["reviewed_at"] is None
    # B's draft is B's own.
    assert client_b.get("/api/profile/draft").json()["draft"]["full_name"] == "Bob Stone"
    assert client_a.get("/api/profile/draft").json()["draft"] is None
    # B submitting does not touch A.
    client_b.post("/api/profile/submit", json={**sample_draft(), "full_name": "Bob Stone", "skills": ["Go"]})
    a_after = client_a.get("/api/profile").json()
    assert [s["value"] for s in a_after["skills"]] == ["Python", "SQL", "Git"]


def test_account_deletion_wipes_profile_tables(client, tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "test.db"))
    sign_in(client, "ada@example.com", "Ada Lovelace")
    client.put("/api/profile/draft", json=sample_draft())
    client.post("/api/profile/submit", json=sample_draft())
    assert client.delete("/api/records/me").status_code == 200
    db = sqlite3.connect(tmp_path / "test.db")
    for table in (
        "education_entries", "experience_entries", "skills", "projects",
        "certifications", "achievements", "preferred_locations", "profile_drafts",
        "reviewed_profile", "targets", "profiles",
    ):
        assert db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0, table
    db.close()


def test_no_resume_bytes_accepted(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    response = client.post(
        "/api/records/resume-metadata",
        json={"file_name": "cv.pdf", "file_type": "application/pdf", "size_bytes": 2048, "content": "raw bytes"},
    )
    assert response.status_code == 422


def _build_v8_database(path) -> None:
    """A Task 14-era database (through v8) with a legacy profile + targets and a
    completed v1 onboarding state for user 1, plus a bare user 2."""
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE schema_migrations (version INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at TEXT NOT NULL)")
    for version, name, sql in MIGRATIONS:
        if version > 7:
            break
        conn.executescript(sql)
        conn.execute("INSERT INTO schema_migrations VALUES (?, ?, 'legacy-test')", (version, name))
    # Legacy data must exist before v8's backfill runs, so apply v8 last.
    conn.execute("INSERT INTO users (email, name, created_at) VALUES ('ada@example.com', 'Ada Lovelace', '2026-01-01T00:00:00+00:00')")
    conn.execute("INSERT INTO users (email, name, created_at) VALUES ('bob@example.com', 'Bob Stone', '2026-01-01T00:00:00+00:00')")
    conn.execute(
        "INSERT INTO profiles (user_id, headline, location, goal, work_mode, preparation_focus, updated_at) VALUES (1, 'Old headline', 'Pune', 'Old goal', 'Remote', 'DSA', '2026-01-02T00:00:00+00:00')"
    )
    conn.execute("INSERT INTO targets (user_id, kind, value, created_at) VALUES (1, 'role', 'SWE', '2026-01-02T00:00:00+00:00')")
    conn.execute("INSERT INTO targets (user_id, kind, value, created_at) VALUES (1, 'company', 'Acme', '2026-01-02T00:00:00+00:00')")
    conn.execute(
        "INSERT INTO onboarding_answers (user_id, answers_json, updated_at) VALUES (1, ?, '2026-01-02T00:00:00+00:00')",
        (json.dumps({"target_role": "SWE"}),),
    )
    conn.commit()
    version, name, sql = MIGRATIONS[7]  # v8 with its backfill
    conn.executescript(sql)
    conn.execute("INSERT INTO schema_migrations VALUES (?, ?, 'legacy-test')", (version, name))
    conn.commit()
    conn.close()


def test_migration_backfill_of_legacy_profile_and_targets(tmp_path, monkeypatch):
    """v9 backfill rule: legacy profiles/targets are preserved and surface as
    manually-entered reviewed values; the v1-completed onboarding state stays
    completed at the current version (established users are not locked out)."""
    db_path = tmp_path / "legacy.db"
    _build_v8_database(db_path)
    monkeypatch.setenv("CAREER_AGENT_MOCK", "true")
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(db_path))
    monkeypatch.setenv("CAREER_AGENT_ENABLE_MOCK_AUTH", "true")
    monkeypatch.setenv("APP_SESSION_SECRET", SECRET)

    ada = TestClient(app)
    sign_in(ada, "ada@example.com", "Ada Lovelace")
    profile = ada.get("/api/profile").json()
    assert profile["location"] == "Pune"
    assert profile["goal"] == "Old goal"
    assert profile["work_mode"] == "Remote"
    assert profile["headline"] == "Old headline"  # legacy field preserved
    assert profile["target_roles"] == ["SWE"]
    assert profile["target_companies"] == ["Acme"]
    assert profile["education"] == []
    state = ada.get("/api/onboarding/state").json()
    assert state["version"] == ONBOARDING_VERSION
    assert state["status"] == "completed"
    assert state["step"] == ONBOARDING_STEPS[-1]

    # A user with no evidence at all starts fresh at the first step.
    bob = TestClient(app)
    sign_in(bob, "bob@example.com", "Bob Stone")
    assert bob.get("/api/onboarding/state").json()["step"] == ONBOARDING_STEPS[0]
    assert bob.get("/api/profile").json()["full_name"] is None
