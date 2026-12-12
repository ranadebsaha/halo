"""Task 19 development-action tests.

The catalog is the reviewed local fixture set, so these tests pin the contract
every action must satisfy (exact title, publisher, canonical HTTPS link,
expected outcome, gap explanation), the extensible taxonomy and its honest
fallbacks, the filter facets, the save/attend/participate states, the fail-loud
rejections, cross-user isolation, deletion coverage, and that the routes never
call a provider in live mode.
"""

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.development_action_schemas import DevelopmentAction
from app.main import app
from app.services.development_actions import (
    ACTION_TYPE_REGISTRY,
    CATALOG,
    allowed_states,
    state_label,
    type_spec,
)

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
    """Mock mode off with a sentinel endpoint: the catalog is a local fixture read,
    so it must answer without contacting the provider."""
    monkeypatch.setenv("CAREER_AGENT_MOCK", "false")
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("CAREER_AGENT_ENABLE_MOCK_AUTH", "true")
    monkeypatch.setenv("APP_SESSION_SECRET", SECRET)
    monkeypatch.setenv("MODEL_BASE_URL", "http://sentinel.invalid")
    monkeypatch.setenv("MODEL_NAME", "sentinel-model")
    return TestClient(app, raise_server_exceptions=False)


def sign_in(client: TestClient, email: str, name: str = "Ada Lovelace") -> None:
    assert client.post("/api/auth/mock-sign-in", json={"name": name, "email": email}).status_code == 200


def test_actions_require_a_session(client):
    assert client.get("/api/development/actions").status_code == 401
    assert client.get("/api/development/actions/engaged").status_code == 401
    assert client.put("/api/development/actions/cs50x-introduction/engagement", json={"state": "saved"}).status_code == 401
    assert client.delete("/api/development/actions/cs50x-introduction/engagement").status_code == 401


def test_every_catalog_item_satisfies_the_action_contract(client):
    sign_in(client, "ada@example.com")
    body = client.get("/api/development/actions").json()
    assert body["mock"] is True
    assert len(body["actions"]) == len(CATALOG) == body["summary"]["catalog_total"]
    seen_ids, seen_urls = set(), set()
    for item in body["actions"]:
        # canonical provenance and a direct actionable link
        assert item["url"].startswith("https://")
        assert item["publisher"] and item["source_title"]
        # the contract fields the UI renders
        assert item["title"] and item["expected_outcome"]
        assert item["gap"] and item["gap_reason"]
        assert item["action_type_label"]
        assert item["difficulty"] in {"beginner", "intermediate", "advanced"}
        assert item["mode"] in {"online", "in-person"}
        assert item["language"]
        assert item["duration_minutes"] > 0
        assert item["engagement"] is None
        assert item["done_state"] in {state["value"] for state in item["engagement_states"]}
        seen_ids.add(item["id"])
        seen_urls.add(item["url"])
    # no duplicated resource and no duplicated id: nothing invented twice
    assert len(seen_ids) == len(body["actions"])
    assert len(seen_urls) == len(body["actions"])


def test_initial_fixtures_cover_the_required_action_kinds(client):
    sign_in(client, "ada@example.com")
    body = client.get("/api/development/actions").json()
    kinds = {item["action_type"] for item in body["actions"]}
    # exact course/video items, coding-platform problems and contests, a research
    # paper, interview/group practice, a project, and a goal-related event
    assert {
        "course",
        "video",
        "documentation",
        "practice_problem",
        "contest",
        "research_paper",
        "assessment",
        "project",
        "event",
    } <= kinds


def test_fixtures_are_labelled_fixtures_and_live_discovery_is_unavailable(client):
    sign_in(client, "ada@example.com")
    body = client.get("/api/development/actions").json()
    assert body["discovery"]["available"] is False
    assert "Live discovery is not enabled" in body["discovery"]["reason"]
    assert body["summary"]["note"].startswith("Engagement states are your own tracked records")


def test_contract_rejects_an_invented_or_malformed_item():
    """The contract fails loud: a non-HTTPS link or a missing explanation cannot
    become a catalog item."""
    base = {
        "id": "made-up-item",
        "action_type": "course",
        "title": "Made up",
        "publisher": "Nobody",
        "source_title": "Nowhere",
        "url": "https://example.com/x",
        "expected_outcome": "Something",
        "gap": "technical_depth",
        "gap_reason": "Because",
        "language": "English",
        "difficulty": "beginner",
        "duration_minutes": 30,
        "mode": "online",
    }
    with pytest.raises(ValidationError):
        DevelopmentAction(**{**base, "url": "http://example.com/x"})
    with pytest.raises(ValidationError):
        DevelopmentAction(**{**base, "gap_reason": ""})
    with pytest.raises(ValidationError):
        DevelopmentAction(**{**base, "user_id": 7})
    assert DevelopmentAction(**base).url == "https://example.com/x"


def test_taxonomy_is_extensible_with_honest_fallbacks():
    # declared types keep their own engagement vocabulary
    assert allowed_states("event") == ("saved", "attending", "attended")
    assert allowed_states("competition") == ("saved", "participating", "participated")
    assert allowed_states("course") == ("saved", "in_progress", "completed")
    # a type nobody declared still works, with a labelled fallback
    assert "languages" not in ACTION_TYPE_REGISTRY
    spec = type_spec("languages")
    assert spec["label"].endswith("(custom action type)")
    assert spec["states"] == ("saved", "in_progress", "completed")
    assert state_label("pondering").endswith("(custom state)")
    assert state_label("attended") == "Attended"


def test_filters_narrow_the_catalog_and_publish_facets(client):
    sign_in(client, "ada@example.com")
    everything = client.get("/api/development/actions").json()
    facets = everything["filters"]
    assert {facet["value"] for facet in facets["action_types"]} >= {"course", "event", "contest"}
    assert any(entry["engagements"] for entry in facets["action_types"])
    assert facets["difficulties"] == ["beginner", "intermediate", "advanced"]
    assert facets["modes"] == ["online", "in-person"]
    assert facets["languages"] == ["English"]

    only_courses = client.get("/api/development/actions", params={"action_type": "course"}).json()
    assert [item["action_type"] for item in only_courses["actions"]] == ["course"]
    assert only_courses["applied_filters"]["action_type"] == "course"
    # facets still describe the whole catalog, so filters can be changed again
    assert len(only_courses["filters"]["action_types"]) == len(facets["action_types"])

    advanced = client.get("/api/development/actions", params={"difficulty": "advanced"}).json()
    assert advanced["actions"] and all(item["difficulty"] == "advanced" for item in advanced["actions"])

    in_person = client.get("/api/development/actions", params={"mode": "in-person"}).json()
    assert in_person["actions"] and all(item["mode"] == "in-person" for item in in_person["actions"])
    # no recorded venue: the UI must say distance is unknown, never estimate it
    for item in in_person["actions"]:
        if item["location"] is None:
            assert item["location_note"].startswith("Distance unknown")

    short = client.get("/api/development/actions", params={"max_duration_minutes": 20}).json()
    assert short["actions"] and all(item["duration_minutes"] <= 20 for item in short["actions"])

    english = client.get("/api/development/actions", params={"language": "english"}).json()
    assert len(english["actions"]) == len(everything["actions"])


def test_unknown_filter_values_fail_loud(client):
    sign_in(client, "ada@example.com")
    assert client.get("/api/development/actions", params={"action_type": "topiary"}).status_code == 422
    assert client.get("/api/development/actions", params={"language": "Klingon"}).status_code == 422
    assert client.get("/api/development/actions", params={"difficulty": "impossible"}).status_code == 422
    assert client.get("/api/development/actions", params={"mode": "telepathy"}).status_code == 422
    assert client.get("/api/development/actions", params={"max_duration_minutes": 0}).status_code == 422


def test_save_progress_and_complete_states_round_trip(client):
    sign_in(client, "ada@example.com")
    saved = client.put("/api/development/actions/leetcode-two-sum/engagement", json={"state": "saved"})
    assert saved.status_code == 200
    item = saved.json()
    assert item["engagement"]["state"] == "saved"
    assert item["engagement"]["state_label"] == "Saved"
    assert item["engagement"]["done"] is False

    in_progress = client.put(
        "/api/development/actions/leetcode-two-sum/engagement",
        json={"state": "in_progress", "note": "  solved the brute force approach  "},
    ).json()
    assert in_progress["engagement"]["state"] == "in_progress"
    assert in_progress["engagement"]["note"] == "solved the brute force approach"

    completed = client.put(
        "/api/development/actions/leetcode-two-sum/engagement", json={"state": "completed"}
    ).json()
    assert completed["engagement"]["done"] is True

    # one row per action: moving the state never duplicates the record
    engaged = client.get("/api/development/actions/engaged").json()
    assert engaged["mock"] is True
    assert len(engaged["actions"]) == 1
    assert engaged["actions"][0]["action_id"] == "leetcode-two-sum"
    assert engaged["actions"][0]["action"]["title"] == "Two Sum"

    catalog = client.get("/api/development/actions").json()
    assert catalog["summary"]["engaged_total"] == 1
    assert catalog["summary"]["engaged_by_state"] == {"completed": 1}
    leetcode = next(item for item in catalog["actions"] if item["id"] == "leetcode-two-sum")
    assert leetcode["engagement"]["state"] == "completed"

    assert client.delete("/api/development/actions/leetcode-two-sum/engagement").status_code == 204
    assert client.get("/api/development/actions/engaged").json()["actions"] == []
    assert client.delete("/api/development/actions/leetcode-two-sum/engagement").status_code == 404


def test_event_and_competition_states_follow_their_own_vocabulary(client):
    sign_in(client, "ada@example.com")
    # events are attended, not completed
    assert (
        client.put(
            "/api/development/actions/toastmasters-club-meeting/engagement", json={"state": "attending"}
        ).json()["engagement"]["state_label"]
        == "Attending"
    )
    attended = client.put(
        "/api/development/actions/toastmasters-club-meeting/engagement", json={"state": "attended"}
    ).json()
    assert attended["engagement"]["done"] is True

    rejected = client.put(
        "/api/development/actions/toastmasters-club-meeting/engagement", json={"state": "completed"}
    )
    assert rejected.status_code == 422
    assert "attending" in rejected.json()["detail"]

    # contests are participated in, not attended
    assert (
        client.put("/api/development/actions/codeforces-contests/engagement", json={"state": "participated"}).json()[
            "engagement"
        ]["done"]
        is True
    )
    assert client.put(
        "/api/development/actions/codeforces-contests/engagement", json={"state": "attended"}
    ).status_code == 422


def test_engagement_rejects_unknown_action_blank_state_and_body_identity(client):
    sign_in(client, "ada@example.com")
    assert client.put("/api/development/actions/not-a-real-action/engagement", json={"state": "saved"}).status_code == 404
    assert client.delete("/api/development/actions/not-a-real-action/engagement").status_code == 404
    assert client.put("/api/development/actions/cs50x-introduction/engagement", json={"state": "   "}).status_code == 422
    assert client.put("/api/development/actions/cs50x-introduction/engagement", json={"state": "saved", "user_id": 1}).status_code == 422
    assert client.put("/api/development/actions/cs50x-introduction/engagement", json={}).status_code == 422


def test_engagements_are_cross_user_isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_MOCK", "true")
    monkeypatch.setenv("CAREER_AGENT_ENABLE_MOCK_AUTH", "true")
    monkeypatch.setenv("APP_SESSION_SECRET", SECRET)
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "shared.db"))
    a, b = TestClient(app), TestClient(app)
    sign_in(a, "ada@example.com")
    assert a.put("/api/development/actions/cs50x-introduction/engagement", json={"state": "completed"}).status_code == 200
    assert len(a.get("/api/development/actions/engaged").json()["actions"]) == 1

    sign_in(b, "bob@example.com")
    assert b.get("/api/development/actions/engaged").json()["actions"] == []
    bob_catalog = b.get("/api/development/actions").json()
    assert all(item["engagement"] is None for item in bob_catalog["actions"])
    assert bob_catalog["summary"]["engaged_total"] == 0
    # bob cannot clear ada's record through the shared action id
    assert b.delete("/api/development/actions/cs50x-introduction/engagement").status_code == 404
    assert len(a.get("/api/development/actions/engaged").json()["actions"]) == 1


def test_deletion_coverage_removes_engagements(client):
    sign_in(client, "ada@example.com")
    client.put("/api/development/actions/cs50x-introduction/engagement", json={"state": "saved"})
    client.put("/api/development/actions/codeforces-contests/engagement", json={"state": "participated"})
    deleted = client.request(
        "DELETE", "/api/profile/career", json={"confirmation": "DELETE MY CAREER PROFILE"}
    ).json()["deleted"]
    assert deleted.get("development_action_engagements", 0) == 2
    assert client.get("/api/development/actions/engaged").json()["actions"] == []

    client.put("/api/development/actions/cs50x-introduction/engagement", json={"state": "saved"})
    client.delete("/api/records/me")
    assert client.get("/api/development/actions").status_code == 401


def test_catalog_is_a_local_fixture_read_in_live_mode(live_client):
    sign_in(live_client, "ada@example.com")
    response = live_client.get("/api/development/actions")
    assert response.status_code == 200
    body = response.json()
    assert body["mock"] is False
    assert len(body["actions"]) == len(CATALOG)
    assert body["discovery"]["available"] is False
    assert live_client.put(
        "/api/development/actions/python-tutorial/engagement", json={"state": "saved"}
    ).status_code == 200
