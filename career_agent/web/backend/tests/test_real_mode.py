"""Real-mode honesty: with mock mode disabled and no endpoint configured, /api/chat
fails with a clear 502, and every structured endpoint fails with a clear 501 saying
only chat is connected — none of them ever returns mock content marked live."""

import pytest

CHAT_PAYLOAD = {
    "task": "career-guidance",
    "messages": [{"role": "user", "content": "Hello"}],
    "source_context": "Some supplied context.",
}

RESUME_PAYLOAD = {"resume_text": "resume", "target_role": "role", "source_context": "context"}
JOBS_PAYLOAD = {**RESUME_PAYLOAD, "job_descriptions": ["jd"]}
CALENDAR_PAYLOAD = {
    "event": {"title": "t", "start": "2026-12-13T09:00:00", "end": "2026-12-13T10:00:00"},
    "source_context": "context",
}
MAIL_PAYLOAD = {"message": "mail", "source_context": "context"}
POSTS_PAYLOAD = {"status": "Selected/Offer/Winner", "details": "details", "source_context": "context"}

STRUCTURED_ENDPOINTS = [
    ("/api/resume/diagnose", RESUME_PAYLOAD),
    ("/api/jobs/match", JOBS_PAYLOAD),
    ("/api/calendar", CALENDAR_PAYLOAD),
    ("/api/mail/triage", MAIL_PAYLOAD),
    ("/api/posts/draft", POSTS_PAYLOAD),
]


def test_chat_returns_502_without_endpoint(real_mode_client):
    response = real_mode_client.post("/api/chat", json=CHAT_PAYLOAD)
    assert response.status_code == 502
    detail = response.json()["detail"]
    assert "MODEL_BASE_URL" in detail and "MODEL_NAME" in detail


@pytest.mark.parametrize("path,payload", STRUCTURED_ENDPOINTS)
def test_structured_endpoints_return_501_in_real_mode(real_mode_client, path, payload):
    response = real_mode_client.post(path, json=payload)
    assert response.status_code == 501
    detail = response.json()["detail"]
    assert "/api/chat" in detail and "only" in detail


def test_health_still_works_in_real_mode(real_mode_client):
    assert real_mode_client.get("/api/health").json()["mock"] is False
