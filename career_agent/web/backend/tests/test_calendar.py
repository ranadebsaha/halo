from urllib.parse import parse_qs, urlparse

from app.services.calendar import build_ics
from app.schemas import CalendarEvent

EVENT = {
    "title": "Hackathon — Team Check-in",
    "start": "2026-12-13T09:00:00+05:30",
    "end": "2026-12-13T10:00:00+05:30",
    "location": "Innovation Lab",
    "reminder_minutes": 60,
    "url": "https://example.invalid/hackathon",
    "notes": "Bring laptop; confirm team of four.",
}


def test_calendar_post_echoes_validated_event_and_ics_url(signed_in_client):
    response = signed_in_client.post("/api/calendar", json={"event": EVENT, "source_context": "Hackathon mail in context."})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["mock"] is True
    # Mock mode echoes the candidate's own schema-validated event (Task 10 editor).
    assert body["event"] == EVENT
    parsed = urlparse(body["ics_url"])
    assert parsed.path == "/api/calendar/ics"
    assert parse_qs(parsed.query)["title"] == [EVENT["title"]]


def test_calendar_ics_download(signed_in_client):
    response = signed_in_client.get("/api/calendar/ics", params=EVENT)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/calendar")
    assert "attachment" in response.headers["content-disposition"]
    text = response.text
    assert text.startswith("BEGIN:VCALENDAR")
    assert "END:VCALENDAR" in text
    assert "BEGIN:VEVENT" in text
    assert "SUMMARY:Hackathon" in text
    assert "DTSTART:20261213T090000" in text
    assert "DTEND:20261213T100000" in text
    assert "TRIGGER:-PT60M" in text


def test_calendar_ics_escapes_special_characters():
    event = CalendarEvent(
        title="Review, sync; with team",
        start="2026-12-13T09:00:00",
        end="2026-12-13T10:00:00",
        notes="Line one\nLine two",
    )
    text = build_ics(event)
    assert "SUMMARY:Review\\, sync\\; with team" in text
    assert "Line one\\nLine two" in text


def test_calendar_rejects_invalid_event(signed_in_client):
    bad = {**EVENT, "reminder_minutes": -5}
    response = signed_in_client.post("/api/calendar", json={"event": bad, "source_context": "ctx"})
    assert response.status_code == 422
    response = signed_in_client.get("/api/calendar/ics", params={"title": "x"})
    assert response.status_code == 422
