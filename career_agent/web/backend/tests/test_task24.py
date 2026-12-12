"""Task 24 end-to-end review: the authorization, privacy, and error-state audit.

These tests walk the routes the app actually registers instead of a hand-written
list, so a new endpoint cannot ship without a session unless somebody adds it to
`PUBLIC_ROUTES` with a reason, cannot answer a request for another user's
records, and cannot reply to a bad request with a server error.

`PUBLIC_ROUTES` is now the health probe, the `.ics` renderer, and the OAuth
handshake. The seven stateless model routes (`/api/chat` plus the six structured
workflows) spend provider budget in live mode, so they require a session too:
`test_the_legacy_passthroughs_now_require_a_session` pins the closure and
`test_a_signed_in_caller_still_gets_the_legacy_answer` proves the workflows
themselves are unchanged.
"""

from __future__ import annotations

from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
import pytest

from app.dependencies import get_current_user  # noqa: F401  (documents the guard under test)
from app.main import app

SECRET = "test-secret-0123456789abcdef0123456789"
PROBE = "probe-7f3c9a"

# Routes that intentionally answer without a session, with the reason each is safe.
PUBLIC_ROUTES: dict[tuple[str, str], str] = {
    ("GET", "/api/health"): "liveness probe: exposes only status and mock",
    ("GET", "/api/calendar/ics"): (
        "pure render of the caller's own query parameters: reads no stored record, calls no provider, "
        "so a download link keeps working when a session expires"
    ),
    ("GET", "/api/auth/google/start"): "OAuth handshake: redirects to Google",
    ("GET", "/api/auth/google/callback"): "OAuth handshake: exchanges the code",
    ("POST", "/api/auth/sign-out"): "clears the caller's own session cookie",
    ("POST", "/api/auth/mock-sign-in"): "test seam, 404 unless explicitly enabled",
    ("POST", "/api/auth/mock-sign-out"): "test seam, 404 unless explicitly enabled",
}

# The stateless model surface, with a valid request for each route. None of these
# reads a stored record, but each spends provider budget in live mode, so Task 24
# closed them to anonymous callers.
LEGACY_STATELESS_ROUTES: dict[tuple[str, str], dict] = {
    ("POST", "/api/chat"): {
        "json": {
            "task": "career-guidance",
            "messages": [{"role": "user", "content": "How should I prepare for a backend role?"}],
            "source_context": "The supplied context names one course.",
        }
    },
    ("POST", "/api/resume/diagnose"): {
        "json": {"resume_text": "resume text", "target_role": "Backend Engineer", "source_context": "context"}
    },
    ("POST", "/api/jobs/match"): {
        "json": {
            "resume_text": "resume text",
            "target_role": "Backend Engineer",
            "job_descriptions": ["job description"],
            "source_context": "context",
        }
    },
    ("POST", "/api/calendar"): {
        "json": {
            "event": {"title": "Prep session", "start": "2026-12-13T09:00:00", "end": "2026-12-13T10:00:00"},
            "source_context": "context",
        }
    },
    ("POST", "/api/mail/triage"): {"json": {"message": "mail message", "source_context": "context"}},
    ("POST", "/api/posts/draft"): {
        "json": {"status": "Selected/Offer/Winner", "details": "details", "source_context": "context"}
    },
    ("POST", "/api/roadmap/suggest"): {"json": {"goal": "goal", "source_context": "context"}},
}

# Read endpoints that take no path parameter, so a second user's call can be
# checked for leakage without inventing identifiers.
PARAMETERLESS_READS = [
    "/api/activity",
    "/api/assistant/context",
    "/api/auth/me",
    "/api/calendar/ics",
    "/api/calendar/workspace",
    "/api/career-map",
    "/api/development/actions",
    "/api/development/actions/engaged",
    "/api/diagnostic/sessions",
    "/api/onboarding/state",
    "/api/profile",
    "/api/profile/draft",
    "/api/records/applications",
    "/api/records/diagnostic-attempts",
    "/api/records/events",
    "/api/records/mail-triage",
    "/api/records/onboarding",
    "/api/records/opportunities",
    "/api/records/profile",
    "/api/records/resume-metadata",
    "/api/records/roadmap",
    "/api/records/social-drafts",
    "/api/records/sources",
    "/api/records/targets",
    "/api/resume/extraction",
]


@pytest.fixture()
def environment(tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_MOCK", "true")
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "review.db"))
    monkeypatch.setenv("CAREER_AGENT_ENABLE_MOCK_AUTH", "true")
    monkeypatch.setenv("APP_SESSION_SECRET", SECRET)
    for var in ("MODEL_BASE_URL", "MODEL_NAME", "MODEL_API_KEY"):
        monkeypatch.delenv(var, raising=False)


def api_routes() -> list[tuple[str, APIRoute]]:
    routes: list[tuple[str, APIRoute]] = []
    for route in app.routes:
        if isinstance(route, APIRoute) and route.path.startswith("/api"):
            for method in sorted(route.methods):
                routes.append((method, route))
    return routes


def dependency_names(dependant) -> set[str]:
    names: set[str] = set()
    for dependency in dependant.dependencies:
        if dependency.call is not None:
            names.add(getattr(dependency.call, "__name__", ""))
        names |= dependency_names(dependency)
    return names


def concrete_path(path: str) -> str:
    """Fill path parameters with a value that cannot exist, so a guarded route
    still fails on authentication rather than on the identifier."""
    return "/".join("999999" if part.startswith("{") and part.endswith("}") else part for part in path.split("/"))


def sign_in(client: TestClient, email: str, name: str = "Review User") -> None:
    response = client.post("/api/auth/mock-sign-in", json={"name": name, "email": email})
    assert response.status_code == 200, response.text


def seed_probe_records(client: TestClient) -> None:
    """One record of every stored kind, all carrying the cross-user probe string."""
    assert client.post("/api/records/targets", json={"kind": "role", "value": f"Backend Engineer {PROBE}"}).status_code == 201
    source = client.post(
        "/api/records/sources",
        json={"kind": "course", "title": f"Course {PROBE}", "url": "https://example.com/course"},
    )
    assert source.status_code == 201, source.text
    assert client.post(
        "/api/records/roadmap", json={"title": f"Finish {PROBE}", "source_id": source.json()["id"]}
    ).status_code == 201
    assert client.post("/api/records/opportunities", json={"title": f"Open role {PROBE}"}).status_code == 201
    event = client.post(
        "/api/records/events",
        json={"title": f"Meetup {PROBE}", "start": "2999-01-05T09:00:00", "end": "2999-01-05T10:00:00"},
    )
    assert event.status_code == 201, event.text
    assert client.post(
        "/api/records/applications",
        # A recorded selection is what unlocks social drafting, so the probe
        # reaches the draft collection too.
        json={"title": f"Selected {PROBE}", "organization": "Example Ltd", "status": "selected"},
    ).status_code == 201
    assert client.post(
        "/api/records/mail-triage",
        json={"status": "Interview Scheduled", "evidence": [f"Mail {PROBE}"], "message_ref": f"ref-{PROBE}"},
    ).status_code == 201
    assert client.post(
        "/api/records/social-drafts", json={"platform": "x", "content": f"Draft {PROBE}"}
    ).status_code == 201
    assert client.post(
        "/api/records/diagnostic-attempts",
        json={"role": f"Role {PROBE}", "answers": {"q1": "a first answer"}},
    ).status_code == 201
    assert client.post(
        "/api/records/resume-metadata",
        json={"file_name": f"resume-{PROBE}.pdf", "file_type": "application/pdf", "size_bytes": 1024},
    ).status_code == 201


def test_every_route_is_declared_public_or_requires_a_session():
    unprotected: list[str] = []
    for method, route in api_routes():
        if (method, route.path) in PUBLIC_ROUTES:
            continue
        if "get_current_user" not in dependency_names(route.dependant):
            unprotected.append(f"{method} {route.path}")
    assert unprotected == [], (
        "These routes answer without an authenticated user and are not in PUBLIC_ROUTES: " + ", ".join(unprotected)
    )


def test_the_public_list_only_names_routes_that_exist():
    registered = {(method, route.path) for method, route in api_routes()}
    for entry in PUBLIC_ROUTES:
        assert entry in registered, f"{entry} is listed as public but is no longer registered"


def test_every_public_route_records_a_reason():
    for entry, reason in PUBLIC_ROUTES.items():
        assert reason.strip(), f"{entry} is public without a stated reason"


def test_anonymous_requests_are_refused_by_every_guarded_route(environment):
    client = TestClient(app)  # no session cookie
    failures: list[str] = []
    for method, route in api_routes():
        if (method, route.path) in PUBLIC_ROUTES:
            continue
        body = {} if method in {"POST", "PUT", "PATCH"} else None
        response = client.request(method, concrete_path(route.path), json=body)
        if response.status_code != 401:
            failures.append(f"{method} {route.path} -> {response.status_code}")
    assert failures == [], "Guarded routes did not answer 401 without a session: " + ", ".join(failures)


@pytest.mark.parametrize("entry", sorted(LEGACY_STATELESS_ROUTES), ids=lambda entry: f"{entry[0]} {entry[1]}")
def test_the_legacy_passthroughs_now_require_a_session(environment, entry):
    """The Task 24 closure: these routes read no stored record, but in live mode
    they spend provider budget, so an anonymous caller must not reach them."""
    method, path = entry
    response = TestClient(app).request(method, path, **LEGACY_STATELESS_ROUTES[entry])
    assert response.status_code == 401, response.text


@pytest.mark.parametrize("entry", sorted(LEGACY_STATELESS_ROUTES), ids=lambda entry: f"{entry[0]} {entry[1]}")
def test_a_signed_in_caller_still_gets_the_legacy_answer(environment, entry):
    """And requiring a session changed nothing else about the workflow."""
    client = TestClient(app)
    sign_in(client, "ada@example.com", "Ada Lovelace")
    seed_probe_records(client)
    method, path = entry
    response = client.request(method, path, **LEGACY_STATELESS_ROUTES[entry])
    assert response.status_code == 200, response.text
    assert PROBE not in response.text


def test_the_public_ics_render_is_identical_with_or_without_a_session(environment):
    """Why the renderer may stay public: its answer depends only on the query."""
    client = TestClient(app)
    sign_in(client, "ada@example.com", "Ada Lovelace")
    seed_probe_records(client)
    params = {"title": "Prep session", "start": "2026-12-13T09:00:00", "end": "2026-12-13T10:00:00"}
    anonymous = TestClient(app).get("/api/calendar/ics", params=params)
    signed_in = client.get("/api/calendar/ics", params=params)
    assert anonymous.status_code == 200 and signed_in.status_code == 200
    assert anonymous.text == signed_in.text
    assert PROBE not in signed_in.text


def test_no_read_route_returns_another_users_records(environment):
    ada = TestClient(app)
    bob = TestClient(app)
    sign_in(ada, "ada@example.com", "Ada Lovelace")
    sign_in(bob, "bob@example.com", "Bob Reviewer")
    seed_probe_records(ada)

    # The probe really is stored, so a clean second-user read means isolation
    # rather than an empty fixture.
    assert PROBE in ada.get("/api/records/roadmap").text
    assert PROBE in ada.get("/api/activity").text

    problems: list[str] = []
    for path in PARAMETERLESS_READS:
        response = bob.get(path)
        if response.status_code >= 500:
            problems.append(f"{path} -> {response.status_code}")
            continue
        if PROBE in response.text:
            problems.append(f"{path} leaked the first user's record")
    assert problems == [], "; ".join(problems)
    assert bob.get("/api/records/roadmap").json() == []
    assert bob.get("/api/records/targets").json() == []
    assert bob.get("/api/development/actions/engaged").json()["actions"] == []


def test_one_users_record_id_is_not_addressable_by_another(environment):
    ada = TestClient(app)
    bob = TestClient(app)
    sign_in(ada, "ada@example.com", "Ada Lovelace")
    sign_in(bob, "bob@example.com", "Bob Reviewer")
    source = ada.post(
        "/api/records/sources",
        json={"kind": "course", "title": f"Course {PROBE}", "url": "https://example.com/course"},
    ).json()
    item = ada.post("/api/records/roadmap", json={"title": f"Finish {PROBE}", "source_id": source["id"]}).json()

    assert bob.patch(f"/api/records/roadmap/{item['id']}", json={"done": True}).status_code == 404
    assert bob.delete(f"/api/records/roadmap/{item['id']}").status_code == 404
    assert bob.delete(f"/api/records/sources/{source['id']}").status_code == 404
    assert bob.get(f"/api/diagnostic/sessions/{item['id']}").status_code == 404
    # Ada's rows are untouched by the refused cross-user writes.
    assert ada.get("/api/records/roadmap").json()[0]["done"] in (False, 0)


def test_bad_requests_are_answered_with_a_json_reason_not_a_server_error(environment):
    client = TestClient(app)
    sign_in(client, "ada@example.com", "Ada Lovelace")

    unknown = client.get("/api/no-such-endpoint")
    assert unknown.status_code == 404
    assert "detail" in unknown.json()

    malformed = client.post("/api/records/targets", content=b"{not json", headers={"Content-Type": "application/json"})
    assert malformed.status_code == 422
    assert "detail" in malformed.json()

    # An identity field in a request body is refused instead of trusted.
    spoofed = client.post("/api/records/targets", json={"kind": "role", "value": "Backend Engineer", "user_id": 1})
    assert spoofed.status_code == 422

    missing_ids = [
        ("GET", "/api/diagnostic/sessions/999999", None),
        ("PATCH", "/api/records/roadmap/999999", {"done": True}),
        ("DELETE", "/api/records/targets/999999", None),
        ("DELETE", "/api/records/events/999999", None),
        ("PATCH", "/api/records/applications/999999", {"status": "interview"}),
    ]
    for method, path, body in missing_ids:
        response = client.request(method, path, json=body)
        assert response.status_code == 404, f"{method} {path} -> {response.status_code}"
        assert "detail" in response.json()


def test_no_response_echoes_the_session_cookie(environment):
    client = TestClient(app)
    sign_in(client, "ada@example.com", "Ada Lovelace")
    seed_probe_records(client)
    token = client.cookies.get("career_agent_session")
    assert token

    echoed = [path for path in PARAMETERLESS_READS if token in client.get(path).text]
    assert echoed == [], "These responses echoed the session cookie: " + ", ".join(echoed)
