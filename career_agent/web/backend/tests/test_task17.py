"""Task 17 adaptive diagnostic tests: two-mode typed flow, reviewed-profile gate,
versioned question bank/rubric, bounded answer-dependent selection, text/code
answer modes, integrity affirmation, transparent dimension feedback, ranked
career paths, market-claim gating, explicit goal confirmation, cross-user
isolation, deletion coverage, and live-mode gating (no provider call)."""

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
    """Mock mode off with a sentinel endpoint configured: proves the diagnostic
    never contacts a provider and fails loud with 502 instead."""
    monkeypatch.setenv("CAREER_AGENT_MOCK", "false")
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("CAREER_AGENT_ENABLE_MOCK_AUTH", "true")
    monkeypatch.setenv("APP_SESSION_SECRET", SECRET)
    monkeypatch.setenv("MODEL_BASE_URL", "http://sentinel.invalid")
    monkeypatch.setenv("MODEL_NAME", "sentinel-model")
    return TestClient(app, raise_server_exceptions=False)


def sign_in(client: TestClient, email: str, name: str) -> None:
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
        "skills": ["Python", "SQL", "Git"],
        "projects": [],
        "certifications": [],
        "achievements": [],
        "links": [],
    }


def reviewed_client(client: TestClient, email: str = "ada@example.com") -> TestClient:
    sign_in(client, email, "Ada Lovelace")
    assert client.post("/api/profile/submit", json=sample_draft()).status_code == 200
    return client


def start_session(client: TestClient, mode: str, **extra) -> dict:
    payload = {"mode": mode, **extra}
    response = client.post("/api/diagnostic/sessions", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def answer_until_done(client: TestClient, session_id: int, texts: dict[str, str] | None = None) -> dict:
    """Drive the adaptive flow: answer the current next_question until none is
    left. `texts` maps question_id -> answer (default: a long detailed answer)."""
    detail = client.get(f"/api/diagnostic/sessions/{session_id}").json()
    answered = 0
    while detail["next_question"] is not None:
        q = detail["next_question"]
        answer = (texts or {}).get(q["question_id"], "A detailed scenario answer that is comfortably longer than one hundred twenty characters in total.")
        response = client.post(
            f"/api/diagnostic/sessions/{session_id}/answers",
            json={"question_id": q["question_id"], "answer": answer},
        )
        assert response.status_code == 200, response.text
        detail = response.json()
        answered += 1
        assert answered <= 10, "question flow must stay bounded at 10"
    return detail


def complete_session(client: TestClient, session_id: int) -> dict:
    response = client.post(f"/api/diagnostic/sessions/{session_id}/complete", json={"integrity_affirmed": True})
    assert response.status_code == 200, response.text
    return response.json()


# --- auth + reviewed-profile gate ---


def test_diagnostic_requires_session(client):
    assert client.post("/api/diagnostic/sessions", json={"mode": "career_discovery"}).status_code == 401
    assert client.get("/api/diagnostic/sessions").status_code == 401


def test_diagnostic_requires_reviewed_profile(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    response = client.post("/api/diagnostic/sessions", json={"mode": "career_discovery"})
    assert response.status_code == 409
    assert "profile" in response.json()["detail"].lower()


# --- start validation ---


def test_goal_diagnostic_requires_an_existing_target(client):
    reviewed_client(client)
    assert client.post("/api/diagnostic/sessions", json={"mode": "goal_diagnostic"}).status_code == 422
    assert client.post("/api/diagnostic/sessions", json={"mode": "goal_diagnostic", "target_role": "Astronaut"}).status_code == 422
    session = start_session(client, "goal_diagnostic", target_role="Backend Engineer")
    assert session["mode"] == "goal_diagnostic"
    assert session["target_role"] == "Backend Engineer"


def test_career_discovery_rejects_target_role_and_extra_fields(client):
    reviewed_client(client)
    assert client.post("/api/diagnostic/sessions", json={"mode": "career_discovery", "target_role": "Backend Engineer"}).status_code == 422
    assert client.post("/api/diagnostic/sessions", json={"mode": "career_discovery", "user_id": 2}).status_code == 422
    assert client.post("/api/diagnostic/sessions", json={"mode": "nonsense"}).status_code == 422


def test_start_returns_bounded_versioned_question_set(client):
    reviewed_client(client)
    session = start_session(client, "career_discovery")
    assert session["question_set_version"] == 1 and session["rubric_version"] == 1
    assert session["mock"] is True
    assert 5 <= len(session["questions"]) <= 10
    assert session["next_question"] is not None
    core_ids = [q["question_id"] for q in session["questions"]]
    assert core_ids[:4] == ["q_cd_1", "q_cd_2", "q_cd_3", "q_cd_4"]


# --- bounded, answer-dependent selection + answer modes ---


def test_selection_is_answer_dependent_and_bounded(client):
    reviewed_client(client)
    # answers without code keywords: the code-mode questions stay unselected
    session = start_session(client, "career_discovery")
    detail = answer_until_done(client, session["id"], texts={
        "q_cd_1": "I mostly enjoyed organising events and explaining concepts to friends.",
        "q_cd_2": "People ask me to explain tricky topics clearly.",
        "q_cd_3": "I built a small event checklist that my team used for a deadline.",
        "q_cd_4": "I prefer hybrid work near Bengaluru.",
    })
    asked_ids = [q["question_id"] for q in detail["questions"]]
    assert len(asked_ids) <= 10
    assert "q_cd_5" not in asked_ids and "q_cd_8" not in asked_ids  # code questions not triggered
    modes = {q["question_id"]: q["answer_mode"] for q in detail["questions"]}
    assert all(modes[qid] == "text" for qid in asked_ids)


def test_code_keyword_unlocks_code_mode_question(client):
    reviewed_client(client)
    session = start_session(client, "career_discovery")
    detail = answer_until_done(client, session["id"], texts={
        "q_cd_1": "I loved writing code and building a small software app for my course.",
    })
    asked_ids = [q["question_id"] for q in detail["questions"]]
    assert "q_cd_5" in asked_ids  # trigger on q_cd_1 contains "code"/"software"/"build"/"app"
    modes = {q["question_id"]: q["answer_mode"] for q in detail["questions"]}
    assert modes["q_cd_5"] == "code"
    assert 5 <= len(asked_ids) <= 10


def test_answer_validation_and_flow_rules(client):
    reviewed_client(client)
    session = start_session(client, "goal_diagnostic", target_role="Backend Engineer")
    sid = session["id"]
    first = session["next_question"]["question_id"]
    assert client.post(f"/api/diagnostic/sessions/{sid}/answers", json={"question_id": first, "answer": "  "}).status_code == 422
    assert client.post(f"/api/diagnostic/sessions/{sid}/answers", json={"question_id": "q_nope", "answer": "x"}).status_code == 422
    assert client.post(f"/api/diagnostic/sessions/{sid}/answers", json={"question_id": first, "answer": "ok", "user_id": 2}).status_code == 422
    ok = client.post(f"/api/diagnostic/sessions/{sid}/answers", json={"question_id": first, "answer": "a real answer"})
    assert ok.status_code == 200
    # re-answering revises in place (still one answer for the question)
    assert client.post(f"/api/diagnostic/sessions/{sid}/answers", json={"question_id": first, "answer": "revised answer"}).status_code == 200
    detail = client.get(f"/api/diagnostic/sessions/{sid}").json()
    assert detail["answers"][first] == "revised answer"
    assert detail["answered_count"] == 1


def test_complete_requires_min_questions_and_integrity(client):
    reviewed_client(client)
    session = start_session(client, "career_discovery")
    sid = session["id"]
    # integrity not affirmed -> 422 (Literal[True] rejects false/missing)
    assert client.post(f"/api/diagnostic/sessions/{sid}/complete", json={"integrity_affirmed": False}).status_code == 422
    assert client.post(f"/api/diagnostic/sessions/{sid}/complete", json={}).status_code == 422
    # fewer than 5 answers -> 409
    q = client.get(f"/api/diagnostic/sessions/{sid}").json()["next_question"]
    client.post(f"/api/diagnostic/sessions/{sid}/answers", json={"question_id": q["question_id"], "answer": "short but real"})
    assert client.post(f"/api/diagnostic/sessions/{sid}/complete", json={"integrity_affirmed": True}).status_code == 409


# --- results: transparent feedback, ranking, market gating, disclaimers ---


def test_goal_diagnostic_result_dimensions_are_evidence_only_and_write_legacy_attempt(client):
    reviewed_client(client)
    session = start_session(client, "goal_diagnostic", target_role="Backend Engineer")
    sid = session["id"]
    detail = answer_until_done(client, session["id"])
    result = complete_session(client, sid)["result"]
    assert result["mode"] == "goal_diagnostic"
    assert result["target_role"] == "Backend Engineer"
    assert result["mock"] is True
    assert result["career_paths"] is None
    assert result["questions_answered"] == len(detail["answers"]) >= 5
    keys = [d["key"] for d in result["dimensions"]]
    assert keys == ["problem_solving", "technical_depth", "communication", "ownership", "planning"]
    for dimension in result["dimensions"]:
        assert dimension["level"] in {"evidenced", "partially_evidenced", "not_evidenced"}
        assert "120 characters" in dimension["rule"]
        for evidence in dimension["evidence"]:
            assert evidence.startswith("Recorded answer to ")
    assert "not an aptitude test" in result["disclaimer"]
    assert result["market"]["available"] is False
    assert "unavailable" in result["market"]["note"]
    # goal diagnostic completion bridges to the legacy attempts list
    attempts = client.get("/api/records/diagnostic-attempts").json()
    assert len(attempts) == 1 and attempts[0]["role"] == "Backend Engineer"
    # completing twice is rejected
    assert client.post(f"/api/diagnostic/sessions/{sid}/complete", json={"integrity_affirmed": True}).status_code == 409


def test_career_discovery_ranks_paths_with_evidence_and_confirm_goal(client):
    reviewed_client(client)
    session = start_session(client, "career_discovery")
    sid = session["id"]
    answer_until_done(client, sid, texts={
        "q_cd_1": "I enjoy writing code and building small software apps; data dashboards also interested me.",
        "q_cd_2": "Teammates ask me to debug their code.",
        "q_cd_3": "I built a Python script that automated my project report.",
        "q_cd_4": "Hybrid work in Bengaluru.",
    })
    result = complete_session(client, sid)["result"]
    paths = result["career_paths"]
    assert 1 <= len(paths) <= 5
    assert paths[0]["rank"] == 1
    assert paths[0]["family"] in {"Software Engineering", "Data & Analytics"}
    assert any("Python" in why or "code" in why for why in paths[0]["why"])
    assert all("evidence" in gap or "dimension" in gap for gap in paths[0]["evidence_gaps"])
    # confirm requires the path to be one of the ranked ones
    assert client.post(f"/api/diagnostic/sessions/{sid}/confirm-goal", json={"path": "Astronaut", "confirmed": True}).status_code == 422
    assert client.post(f"/api/diagnostic/sessions/{sid}/confirm-goal", json={"path": paths[0]["family"], "confirmed": False}).status_code == 422
    confirmed = client.post(f"/api/diagnostic/sessions/{sid}/confirm-goal", json={"path": paths[0]["family"], "confirmed": True})
    assert confirmed.status_code == 200
    assert confirmed.json()["confirmed_goal"] == paths[0]["family"]
    targets = client.get("/api/records/targets").json()
    assert any(t["kind"] == "role" and t["value"] == paths[0]["family"] for t in targets)
    # second confirmation is rejected
    assert client.post(f"/api/diagnostic/sessions/{sid}/confirm-goal", json={"path": paths[0]["family"], "confirmed": True}).status_code == 409


def test_confirm_goal_blocked_for_goal_diagnostic_sessions(client):
    reviewed_client(client)
    session = start_session(client, "goal_diagnostic", target_role="Backend Engineer")
    sid = session["id"]
    answer_until_done(client, sid)
    complete_session(client, sid)
    assert client.post(f"/api/diagnostic/sessions/{sid}/confirm-goal", json={"path": "Software Engineering", "confirmed": True}).status_code == 409


def test_market_context_shown_only_with_verified_supplied_source_and_freshness(client):
    reviewed_client(client)
    bad = {"mode": "career_discovery", "market_context": {"source": "http://insecure.example", "as_of": "2026-12-08"}}
    assert client.post("/api/diagnostic/sessions", json=bad).status_code == 422
    bad_date = {"mode": "career_discovery", "market_context": {"source": "https://dol.gov/oes", "as_of": "not-a-date"}}
    assert client.post("/api/diagnostic/sessions", json=bad_date).status_code == 422
    session = start_session(client, "career_discovery", market_context={"source": "https://dol.gov/oes/current", "as_of": "2026-12-08"})
    sid = session["id"]
    answer_until_done(client, sid)
    result = complete_session(client, sid)["result"]
    assert result["market"]["available"] is True
    assert result["market"]["source"] == "https://dol.gov/oes/current"
    assert result["market"]["as_of"] == "2026-12-08"


# --- isolation, deletion, live gating ---


def test_sessions_are_cross_user_isolated(client, tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "shared.db"))
    a = reviewed_client(TestClient(app), "ada@example.com")
    b = TestClient(app)
    sign_in(b, "bob@example.com", "Bob Stone")
    assert b.post("/api/profile/submit", json=sample_draft()).status_code == 200
    session = start_session(a, "career_discovery")
    sid = session["id"]
    assert b.get(f"/api/diagnostic/sessions/{sid}").status_code == 404
    assert b.post(f"/api/diagnostic/sessions/{sid}/answers", json={"question_id": "q_cd_1", "answer": "x"}).status_code == 404
    assert b.delete(f"/api/diagnostic/sessions/{sid}").status_code == 404
    assert b.get("/api/diagnostic/sessions").json() == []


def test_session_delete_removes_answers_and_account_and_career_deletion_cover(client, tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "test.db"))
    reviewed_client(client)
    session = start_session(client, "career_discovery")
    sid = session["id"]
    answer_until_done(client, sid)
    assert client.delete(f"/api/diagnostic/sessions/{sid}").status_code == 204
    assert client.get(f"/api/diagnostic/sessions/{sid}").status_code == 404
    assert client.get("/api/diagnostic/sessions").json() == []

    # career-profile deletion wipes sessions + answers
    session2 = start_session(client, "goal_diagnostic", target_role="Backend Engineer")
    answer_until_done(client, session2["id"])
    deleted = client.request("DELETE", "/api/profile/career", json={"confirmation": "DELETE MY CAREER PROFILE"}).json()["deleted"]
    assert deleted.get("diagnostic_sessions", 0) >= 1
    assert deleted.get("diagnostic_answers", 0) >= 5
    assert client.get("/api/diagnostic/sessions").json() == []
    # reviewed-profile gate is back after career-profile deletion
    assert client.post("/api/diagnostic/sessions", json={"mode": "career_discovery"}).status_code == 409

    # full account deletion also covers sessions + answers
    reviewed_client(client, "ada@example.com")
    session3 = start_session(client, "career_discovery")
    answer_until_done(client, session3["id"])
    deleted = client.delete("/api/records/me").json()["deleted"]
    assert deleted.get("diagnostic_sessions", 0) >= 1
    assert deleted.get("diagnostic_answers", 0) >= 5


def test_live_mode_is_gated_and_never_calls_provider(live_client):
    sign_in(live_client, "ada@example.com", "Ada Lovelace")
    live_client.post("/api/profile/submit", json=sample_draft())
    response = live_client.post("/api/diagnostic/sessions", json={"mode": "career_discovery"})
    assert response.status_code == 502
    assert "gated" in response.json()["detail"]
    assert live_client.get("/api/diagnostic/sessions").status_code == 502
