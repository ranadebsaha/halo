"""Render a calendar event as an RFC 5545 .ics payload."""

from __future__ import annotations

from ..schemas import CalendarEvent


def _escape(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\n", "\\n")
    )


def _to_ics_datetime(value: str) -> str:
    """Accept ISO input and emit a floating local time in basic format."""
    compact = value.replace("-", "").replace(":", "")
    date_part, _, time_part = compact.partition("T")
    time_part = (time_part or "000000")[:6].ljust(6, "0")
    return f"{date_part}T{time_part}"


def build_ics(event: CalendarEvent) -> str:
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//career-agent//private//EN",
        "BEGIN:VEVENT",
        f"SUMMARY:{_escape(event.title)}",
        f"DTSTART:{_to_ics_datetime(event.start)}",
        f"DTEND:{_to_ics_datetime(event.end)}",
    ]
    if event.location:
        lines.append(f"LOCATION:{_escape(event.location)}")
    if event.url:
        lines.append(f"URL:{_escape(event.url)}")
    if event.notes:
        lines.append(f"DESCRIPTION:{_escape(event.notes)}")
    lines += [
        "BEGIN:VALARM",
        "ACTION:DISPLAY",
        f"TRIGGER:-PT{event.reminder_minutes}M",
        f"DESCRIPTION:{_escape(event.title)}",
        "END:VALARM",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    return "\r\n".join(lines) + "\r\n"
