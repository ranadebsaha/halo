"""Task 12 regression tests: with mock mode off and a stubbed private endpoint, every
implemented endpoint (/api/chat plus the six structured workflows in connection
order) parses typed model output, validates it against its schema, and enforces
source grounding. Valid output returns 200 with mock=false; malformed, invalid, or
ungrounded output returns a clear 502 and never mock content."""

import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app

from tests.conftest import configure_session, sign_in

CTX = (
    "JD requires DSA and team projects. Practice source: https://practice.example.com/dsa. "
    "Playlist: https://videos.example.com/playlist. NPTEL: https://nptel.example.com/course."
)

CHAT_PAYLOAD = {"task": "career-guidance", "messages": [{"role": "user", "content": "How do I prepare?"}], "source_context": CTX}
RESUME_PAYLOAD = {"resume_text": "Final-year CSE student; Python, SQL.", "target_role": "Graduate SWE", "source_context": CTX}
CALENDAR_PAYLOAD = {
    "event": {"title": "Hackathon", "start": "2026-12-13T09:00:00", "end": "2026-12-13T10:00:00"},
    "source_context": CTX,
}
JOBS_PAYLOAD = {**RESUME_PAYLOAD, "job_descriptions": ["Graduate SWE: DSA, Git workflows."]}
MAIL_PAYLOAD = {"message": "Your interview is scheduled for Dec 12 at 10:00 IST.", "source_context": CTX}
POSTS_PAYLOAD = {"status": "Selected/Offer/Winner", "details": "Selected for the graduate program.", "source_context": CTX}
ROADMAP_PAYLOAD = {"goal": "Become a graduate SWE", "target_role": "Graduate SWE", "source_context": CTX}

VALID = {
    "/api/chat": "Prepare DSA using the supplied practice source and playlist.",
    "/api/resume/diagnose": json.dumps({"questions": ["Scenario 1: re-plan a moved deadline?", "Scenario 2: unblock a teammate?", "Scenario 3: learn a tool in two days?"]}),
    "/api/calendar": json.dumps({
        "title": "Hackathon", "start": "2026-12-13T09:00:00", "end": "2026-12-13T10:00:00",
        "location": "Lab", "reminder_minutes": 60, "url": "https://practice.example.com/dsa", "notes": "Bring a laptop.",
    }),
    "/api/jobs/match": json.dumps({
        "gaps": [{"skill": "DSA", "evidence": "The JD requires DSA; the resume does not evidence it."}],
        "resources": ["Practice source: https://practice.example.com/dsa"],
    }),
    "/api/mail/triage": json.dumps({
        "status": "Interview Scheduled",
        "evidence": ["Message quotes \"interview is scheduled\"."],
        "checklist_48h": ["Confirm the meeting link and time zone."],
    }),
    "/api/posts/draft": json.dumps({"linkedin": "A longer, formal LinkedIn announcement of the selection.", "x": "Short X post about the selection!"}),
    "/api/roadmap/suggest": json.dumps({
        "suggestions": [
            {"title": "Work through the supplied DSA practice source.", "source_url": "https://practice.example.com/dsa"},
            {"title": "Watch the supplied playlist.", "source_url": "https://videos.example.com/playlist"},
        ]
    }),
}

PAYLOADS = {
    "/api/chat": CHAT_PAYLOAD,
    "/api/resume/diagnose": RESUME_PAYLOAD,
    "/api/calendar": CALENDAR_PAYLOAD,
    "/api/jobs/match": JOBS_PAYLOAD,
    "/api/mail/triage": MAIL_PAYLOAD,
    "/api/posts/draft": POSTS_PAYLOAD,
    "/api/roadmap/suggest": ROADMAP_PAYLOAD,
}


class _FakeResponse:
    def __init__(self, content: str):
        self._content = content

    def raise_for_status(self) -> None:
        return None

    def json(self):
        return {"choices": [{"message": {"content": self._content}}]}


@pytest.fixture()
def live_client(tmp_path, monkeypatch):
    """Mock mode off with a configured (stubbed) endpoint, signed in."""
    configure_session(tmp_path, monkeypatch, mock=False)
    monkeypatch.setenv("MODEL_BASE_URL", "http://model.test")
    monkeypatch.setenv("MODEL_NAME", "test-model")
    monkeypatch.delenv("MODEL_API_KEY", raising=False)
    client = TestClient(app, raise_server_exceptions=False)
    sign_in(client)
    return client


def install_model(monkeypatch, content: str) -> dict:
    """Stub httpx.post to return `content` as the assistant message; capture the request."""
    captured: dict = {}

    def fake_post(url, headers=None, json=None, timeout=None):
        captured.update(url=url, headers=headers or {}, json=json or {})
        return _FakeResponse(content)

    monkeypatch.setattr(httpx, "post", fake_post)
    return captured


@pytest.mark.parametrize("path", sorted(VALID))
def test_valid_model_output_returns_live_typed_response(live_client, monkeypatch, path):
    install_model(monkeypatch, VALID[path])
    response = live_client.post(path, json=PAYLOADS[path])
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["mock"] is False


def test_chat_live_reply_is_returned(live_client, monkeypatch):
    install_model(monkeypatch, VALID["/api/chat"])
    body = live_client.post("/api/chat", json=CHAT_PAYLOAD).json()
    assert body["reply"] == VALID["/api/chat"]
    assert body["task"] == "career-guidance"


def test_resume_live_questions_are_typed(live_client, monkeypatch):
    install_model(monkeypatch, VALID["/api/resume/diagnose"])
    body = live_client.post("/api/resume/diagnose", json=RESUME_PAYLOAD).json()
    assert body["questions"] == json.loads(VALID["/api/resume/diagnose"])["questions"]


def test_calendar_live_event_is_typed_and_ics_built(live_client, monkeypatch):
    install_model(monkeypatch, VALID["/api/calendar"])
    body = live_client.post("/api/calendar", json=CALENDAR_PAYLOAD).json()
    event = json.loads(VALID["/api/calendar"])
    assert body["event"] == event
    assert body["ics_url"].startswith("/api/calendar/ics?")
    assert "Hackathon" in body["ics_url"]


def test_calendar_accepts_fenced_json(live_client, monkeypatch):
    install_model(monkeypatch, f"```json\n{VALID['/api/calendar']}\n```")
    response = live_client.post("/api/calendar", json=CALENDAR_PAYLOAD)
    assert response.status_code == 200, response.text
    assert response.json()["mock"] is False


def test_jobs_live_match_is_typed(live_client, monkeypatch):
    install_model(monkeypatch, VALID["/api/jobs/match"])
    body = live_client.post("/api/jobs/match", json=JOBS_PAYLOAD).json()
    payload = json.loads(VALID["/api/jobs/match"])
    assert body["gaps"] == payload["gaps"]
    assert body["resources"] == payload["resources"]


def test_mail_live_triage_actionable_keeps_checklist(live_client, monkeypatch):
    install_model(monkeypatch, VALID["/api/mail/triage"])
    body = live_client.post("/api/mail/triage", json=MAIL_PAYLOAD).json()
    assert body["status"] == "Interview Scheduled"
    assert body["checklist_48h"] == ["Confirm the meeting link and time zone."]


def test_mail_live_triage_non_actionable_has_no_checklist(live_client, monkeypatch):
    payload = {"message": "We were unable to move forward with your application.", "source_context": CTX}
    install_model(monkeypatch, json.dumps({
        "status": "Rejected",
        "evidence": ["Message quotes \"unable to move forward\"."],
        "checklist_48h": None,
    }))
    body = live_client.post("/api/mail/triage", json=payload).json()
    assert body["status"] == "Rejected"
    assert body["checklist_48h"] is None


def test_posts_live_drafts_are_typed_and_distinct(live_client, monkeypatch):
    install_model(monkeypatch, VALID["/api/posts/draft"])
    body = live_client.post("/api/posts/draft", json=POSTS_PAYLOAD).json()
    payload = json.loads(VALID["/api/posts/draft"])
    assert body["linkedin"] == payload["linkedin"]
    assert body["x"] == payload["x"]


def test_roadmap_live_suggestions_are_typed(live_client, monkeypatch):
    install_model(monkeypatch, VALID["/api/roadmap/suggest"])
    body = live_client.post("/api/roadmap/suggest", json=ROADMAP_PAYLOAD).json()
    assert body["suggestions"] == json.loads(VALID["/api/roadmap/suggest"])["suggestions"]


MALFORMED = {
    "/api/chat": "",
    "/api/resume/diagnose": "this is not json at all",
    "/api/calendar": json.dumps({"title": ""}),
    "/api/jobs/match": json.dumps({"gaps": [], "resources": []}),
    "/api/mail/triage": json.dumps({"status": "NotAStatus", "evidence": ["x"]}),
    "/api/posts/draft": json.dumps({"linkedin": "same", "x": "same"}),
    "/api/roadmap/suggest": json.dumps({"suggestions": []}),
}


@pytest.mark.parametrize("path", sorted(MALFORMED))
def test_malformed_or_invalid_model_output_returns_502(live_client, monkeypatch, path):
    install_model(monkeypatch, MALFORMED[path])
    response = live_client.post(path, json=PAYLOADS[path])
    assert response.status_code == 502
    assert response.json()["detail"]
    assert response.json().get("mock") is not True


def test_resume_schema_violation_wrong_question_count(live_client, monkeypatch):
    install_model(monkeypatch, json.dumps({"questions": ["only one?", "only two?"]}))
    assert live_client.post("/api/resume/diagnose", json=RESUME_PAYLOAD).status_code == 502


def test_mail_actionable_status_without_checklist_is_rejected(live_client, monkeypatch):
    install_model(monkeypatch, json.dumps({
        "status": "Coding Test", "evidence": ["Message quotes \"coding test\"."], "checklist_48h": None,
    }))
    payload = {"message": "A coding test is scheduled.", "source_context": CTX}
    assert live_client.post("/api/mail/triage", json=payload).status_code == 502


UNGROUNDED = {
    "/api/chat": "See https://ungrounded.example.com/advice for details.",
    "/api/resume/diagnose": json.dumps({"questions": ["Scenario 1?", "Scenario 2?", "Read https://ungrounded.example.com/x first?"]}),
    "/api/calendar": json.dumps({
        "title": "Hackathon", "start": "2026-12-13T09:00:00", "end": "2026-12-13T10:00:00",
        "url": "https://ungrounded.example.com/event", "reminder_minutes": 60,
    }),
    "/api/jobs/match": json.dumps({
        "gaps": [{"skill": "DSA", "evidence": "Required by the JD."}],
        "resources": ["https://ungrounded.example.com/course"],
    }),
    "/api/mail/triage": json.dumps({
        "status": "Shortlisted", "evidence": ["Message quotes \"a phrase not in the message\"."], "checklist_48h": ["Prep."],
    }),
    "/api/posts/draft": json.dumps({"linkedin": "Selected! See https://ungrounded.example.com/offer.", "x": "Selected!"}),
    "/api/roadmap/suggest": json.dumps({"suggestions": [{"title": "Do something.", "source_url": "https://ungrounded.example.com/x"}]}),
}


@pytest.mark.parametrize("path", sorted(UNGROUNDED))
def test_ungrounded_model_output_returns_502(live_client, monkeypatch, path):
    install_model(monkeypatch, UNGROUNDED[path])
    response = live_client.post(path, json=PAYLOADS[path])
    assert response.status_code == 502
    detail = response.json()["detail"]
    assert "source context" in detail or "quote" in detail
    assert response.json().get("mock") is not True


def test_roadmap_suggestion_without_source_url_is_rejected(live_client, monkeypatch):
    install_model(monkeypatch, json.dumps({"suggestions": [{"title": "Do something.", "source_url": ""}]}))
    assert live_client.post("/api/roadmap/suggest", json=ROADMAP_PAYLOAD).status_code == 502


def test_live_request_carries_minimum_necessary_data(live_client, monkeypatch):
    captured = install_model(monkeypatch, VALID["/api/jobs/match"])
    response = live_client.post("/api/jobs/match", json=JOBS_PAYLOAD)
    assert response.status_code == 200
    sent = captured["json"]
    assert sent["model"] == "test-model"
    assert sent["messages"][0]["role"] == "system"
    assert len(sent["messages"]) == 2
    user_message = sent["messages"][1]["content"]
    assert CTX in user_message
    assert JOBS_PAYLOAD["job_descriptions"][0] in user_message
    assert JOBS_PAYLOAD["resume_text"] in user_message
    # No identity or account data is ever sent to the provider.
    assert "user_id" not in json.dumps(sent)
    assert "email" not in json.dumps(sent)
    # Server-only endpoint configuration: no API key configured -> no auth header.
    assert "Authorization" not in captured["headers"]
    assert captured["url"] == "http://model.test/chat/completions"


def test_api_key_is_sent_only_as_bearer_header(live_client, monkeypatch):
    monkeypatch.setenv("MODEL_API_KEY", "test-key")
    captured = install_model(monkeypatch, VALID["/api/chat"])
    assert live_client.post("/api/chat", json=CHAT_PAYLOAD).status_code == 200
    assert captured["headers"]["Authorization"] == "Bearer test-key"


def test_provider_transport_failure_returns_502(live_client, monkeypatch):
    def failing_post(*args, **kwargs):
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr(httpx, "post", failing_post)
    response = live_client.post("/api/chat", json=CHAT_PAYLOAD)
    assert response.status_code == 502
    assert "Private model request failed" in response.json()["detail"]


def test_mock_mode_never_contacts_a_provider(signed_in_client, monkeypatch):
    def forbidden_post(*args, **kwargs):
        raise AssertionError("provider contacted while mock mode is on")

    monkeypatch.setattr(httpx, "post", forbidden_post)
    for path, payload in (
        ("/api/chat", CHAT_PAYLOAD),
        ("/api/resume/diagnose", RESUME_PAYLOAD),
        ("/api/calendar", CALENDAR_PAYLOAD),
        ("/api/jobs/match", JOBS_PAYLOAD),
        ("/api/mail/triage", MAIL_PAYLOAD),
        ("/api/posts/draft", POSTS_PAYLOAD),
        ("/api/roadmap/suggest", ROADMAP_PAYLOAD),
    ):
        response = signed_in_client.post(path, json=payload)
        assert response.status_code == 200, (path, response.text)
        assert response.json()["mock"] is True
