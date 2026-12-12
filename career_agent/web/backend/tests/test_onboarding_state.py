"""Server-owned versioned onboarding state (Tasks 14-15): lazy creation, strict
schemas, validated forward/back transitions, cross-user isolation, the
migration backfill rules, and account-deletion coverage."""

import sqlite3

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.db.migrations import MIGRATIONS
from app.main import app
from app.record_schemas import OnboardingAdvance, OnboardingBack
from app.services.onboarding import (
    ONBOARDING_STEPS,
    ONBOARDING_VERSION,
    OnboardingTransitionError,
    advance,
    advance_to_completed,
    initial_fields,
    regress,
)

SECRET = "test-secret-0123456789abcdef0123456789"
FIRST_STEP = ONBOARDING_STEPS[0]
LAST_STEP = ONBOARDING_STEPS[-1]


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


def walk_to_completed(client: TestClient) -> None:
    for step in ONBOARDING_STEPS:
        assert client.post("/api/onboarding/advance", json={"step": step}).status_code == 200


def test_state_endpoints_require_session(client):
    assert client.get("/api/onboarding/state").status_code == 401
    assert client.post("/api/onboarding/advance", json={"step": FIRST_STEP}).status_code == 401
    assert client.post("/api/onboarding/back", json={"step": FIRST_STEP}).status_code == 401


def test_first_time_user_gets_lazy_in_progress_state(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    response = client.get("/api/onboarding/state")
    assert response.status_code == 200
    state = response.json()
    assert state["version"] == ONBOARDING_VERSION
    assert state["step"] == ONBOARDING_STEPS[0]
    assert state["status"] == "in_progress"
    assert state["completed_at"] is None
    assert state["created_at"] and state["updated_at"]
    assert "user_id" not in state


def test_step_ordering_and_resume_after_refresh(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    for index, step in enumerate(ONBOARDING_STEPS[:-1]):
        state = client.post("/api/onboarding/advance", json={"step": step}).json()
        assert state["step"] == ONBOARDING_STEPS[index + 1]
        assert state["status"] == "in_progress"
    # A later read (refresh / re-sign-in) resumes at the server-recorded step.
    resumed = client.get("/api/onboarding/state").json()
    assert resumed["step"] == LAST_STEP
    assert resumed["status"] == "in_progress"
    # Completing the last step finishes the version.
    final = client.post("/api/onboarding/advance", json={"step": LAST_STEP}).json()
    assert final["status"] == "completed"
    assert final["completed_at"]
    assert client.get("/api/onboarding/state").json()["status"] == "completed"


def test_repeat_advance_after_completion_is_rejected(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    walk_to_completed(client)
    response = client.post("/api/onboarding/advance", json={"step": LAST_STEP})
    assert response.status_code == 409
    assert "already completed" in response.json()["detail"]


def test_out_of_order_advance_is_rejected(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    # Skipping ahead to a later step is an invalid jump.
    response = client.post("/api/onboarding/advance", json={"step": ONBOARDING_STEPS[2]})
    assert response.status_code == 409
    assert "Out-of-order" in response.json()["detail"]


def test_back_transitions_are_explicit_and_safe(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    client.post("/api/onboarding/advance", json={"step": FIRST_STEP})
    client.post("/api/onboarding/advance", json={"step": ONBOARDING_STEPS[1]})
    assert client.get("/api/onboarding/state").json()["step"] == ONBOARDING_STEPS[2]
    # Back to an earlier step works and keeps in-progress status.
    back = client.post("/api/onboarding/back", json={"step": FIRST_STEP}).json()
    assert back["step"] == FIRST_STEP and back["status"] == "in_progress"
    # Back to the current or a later step is rejected.
    assert client.post("/api/onboarding/back", json={"step": ONBOARDING_STEPS[2]}).status_code == 409
    assert client.post("/api/onboarding/back", json={"step": FIRST_STEP}).status_code == 409
    # After completion, back is rejected too.
    walk_to_completed(client)
    assert client.post("/api/onboarding/back", json={"step": FIRST_STEP}).status_code == 409


def test_unknown_step_rejected_by_schema(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    assert client.post("/api/onboarding/advance", json={"step": "bogus"}).status_code == 422
    assert client.post("/api/onboarding/back", json={"step": "bogus"}).status_code == 422


def test_body_user_id_and_extra_fields_rejected(client):
    sign_in(client, "ada@example.com", "Ada Lovelace")
    assert client.post("/api/onboarding/advance", json={"step": FIRST_STEP, "user_id": 2}).status_code == 422
    assert client.post("/api/onboarding/advance", json={"step": FIRST_STEP, "status": "completed"}).status_code == 422
    assert client.post("/api/onboarding/back", json={"step": FIRST_STEP, "user_id": 2}).status_code == 422


def test_schema_step_literals_are_pinned_to_the_state_machine():
    for model in (OnboardingAdvance, OnboardingBack):
        annotation = model.model_fields["step"].annotation
        assert set(annotation.__args__) == set(ONBOARDING_STEPS)
    with pytest.raises(ValidationError):
        OnboardingAdvance.model_validate({"step": "not-a-step"})
    with pytest.raises(ValidationError):
        OnboardingAdvance.model_validate({"step": FIRST_STEP, "user_id": 1})


def test_cross_user_isolation(tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_MOCK", "true")
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "shared.db"))
    monkeypatch.setenv("CAREER_AGENT_ENABLE_MOCK_AUTH", "true")
    monkeypatch.setenv("APP_SESSION_SECRET", SECRET)
    client_a = TestClient(app)
    client_b = TestClient(app)
    sign_in(client_a, "ada@example.com", "Ada Lovelace")
    sign_in(client_b, "bob@example.com", "Bob Stone")

    walk_to_completed(client_a)
    # B still has its own independent, incomplete state.
    assert client_b.get("/api/onboarding/state").json()["status"] == "in_progress"
    # B advancing does not touch A's completed state.
    walk_to_completed(client_b)
    assert client_a.get("/api/onboarding/state").json()["status"] == "completed"
    assert client_b.get("/api/onboarding/state").json()["status"] == "completed"


def test_account_deletion_wipes_onboarding_state(client, tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "test.db"))
    sign_in(client, "ada@example.com", "Ada Lovelace")
    walk_to_completed(client)
    assert client.delete("/api/records/me").status_code == 200
    db = sqlite3.connect(tmp_path / "test.db")
    assert db.execute("SELECT COUNT(*) FROM onboarding_state").fetchone()[0] == 0
    db.close()


def test_state_machine_rejects_out_of_order_stale_and_unknown():
    state = {**initial_fields(), "created_at": "t", "updated_at": "t"}
    with pytest.raises(OnboardingTransitionError):
        advance(state, ONBOARDING_STEPS[1], "now")
    with pytest.raises(OnboardingTransitionError):
        advance({**state, "version": ONBOARDING_VERSION - 1}, FIRST_STEP, "now")
    with pytest.raises(OnboardingTransitionError):
        advance(state, "not-a-step", "now")
    with pytest.raises(OnboardingTransitionError):
        regress(state, ONBOARDING_STEPS[1])
    done = advance_to_completed(state, "now")
    assert done["status"] == "completed"
    with pytest.raises(OnboardingTransitionError):
        regress(done, FIRST_STEP)


def _build_v7_database(path) -> None:
    """Create a database at migration v7 with two users: one with saved
    onboarding answers (persisted completion evidence), one without."""
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE schema_migrations (version INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at TEXT NOT NULL)")
    for version, name, sql in MIGRATIONS:
        if version > 7:
            break
        conn.executescript(sql)
        conn.execute("INSERT INTO schema_migrations VALUES (?, ?, 'backfill-test')", (version, name))
    conn.execute("INSERT INTO users (email, name, created_at) VALUES ('ada@example.com', 'Ada Lovelace', '2026-01-01T00:00:00+00:00')")
    conn.execute("INSERT INTO users (email, name, created_at) VALUES ('bob@example.com', 'Bob Stone', '2026-01-01T00:00:00+00:00')")
    conn.execute(
        "INSERT INTO onboarding_answers (user_id, answers_json, updated_at) VALUES (1, ?, '2026-01-02T00:00:00+00:00')",
        ('{"target_role": "SWE", "work_mode": "Remote", "preparation_focus": "DSA"}',),
    )
    conn.commit()
    conn.close()


def test_migration_backfill_rule(tmp_path, monkeypatch):
    """Backfill uses only persisted evidence: saved non-empty onboarding answers
    mean completed; the v9 rule keeps v1-completed users completed at the current
    version (never locked out) and restarts v1-in-progress users at 'resume'."""
    db_path = tmp_path / "legacy.db"
    _build_v7_database(db_path)
    monkeypatch.setenv("CAREER_AGENT_MOCK", "true")
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(db_path))
    monkeypatch.setenv("CAREER_AGENT_ENABLE_MOCK_AUTH", "true")
    monkeypatch.setenv("APP_SESSION_SECRET", SECRET)

    ada = TestClient(app)
    sign_in(ada, "ada@example.com", "Ada Lovelace")
    state = ada.get("/api/onboarding/state").json()
    assert state["status"] == "completed"
    assert state["version"] == ONBOARDING_VERSION
    assert state["step"] == LAST_STEP
    assert state["completed_at"] == "2026-01-02T00:00:00+00:00"

    bob = TestClient(app)
    sign_in(bob, "bob@example.com", "Bob Stone")
    bob_state = bob.get("/api/onboarding/state").json()
    assert bob_state["status"] == "in_progress"
    assert bob_state["step"] == FIRST_STEP
    assert bob_state["version"] == ONBOARDING_VERSION
