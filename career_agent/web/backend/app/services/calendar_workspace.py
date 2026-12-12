"""Task 23 calendar workspace: month, agenda, learning plans, and completion
history derived from persisted, user-scoped records only.

Rules this module keeps:

1. Only recorded dates. An event appears in a month because its stored `start`
   is in that month; a completion appears in the history because the record
   carries a completion timestamp. Requested actions without a date are listed
   as learning plans with the explicit note that no due date is recorded — no
   date or deadline is ever invented.
2. Nothing is claimed that is not stored. An event is "past" or "upcoming"
   against the current UTC time, and an unreadable stored start is reported in
   `unscheduled` with a note instead of being silently dropped or guessed.
3. This is a read. It never calls a provider and never writes; `.ics` export
   stays the only external path, and Google Calendar sync remains a separate
   blocked integration.
"""

from __future__ import annotations

import calendar as calendar_module
from datetime import datetime, timedelta, timezone

from ..db.repository import Repository
from .development_actions import find_action, state_label, type_spec

AGENDA_LIMIT = 20
HISTORY_LIMIT = 50
MONTH_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"

NOTES: dict[str, str] = {
    "clock": "Upcoming and past are split against the current UTC time.",
    "dates": (
        "Only dates you recorded are shown. Actions without a recorded date are listed as plans, "
        "never given a deadline."
    ),
    "sync": (
        "Google Calendar sync is not connected. Downloading an .ics file is the only export, and "
        "reading Gmail is a separate, unapproved integration."
    ),
}


def parse_month(value: str) -> tuple[int, int]:
    """`YYYY-MM` → (year, month). Raises ValueError for anything else."""
    if len(value) != 7 or value[4] != "-":
        raise ValueError("month must be formatted YYYY-MM")
    year_text, month_text = value.split("-", 1)
    year, month = int(year_text), int(month_text)
    if year < 1970 or year > 2999 or not 1 <= month <= 12:
        raise ValueError("month must be a real calendar month between 1970-01 and 2999-12")
    return year, month


def _parse_datetime(value: str | None) -> datetime | None:
    """Parse a stored timestamp. Naive values are treated as UTC; anything else is
    reported as unreadable rather than guessed."""
    if not value:
        return None
    candidate = value.strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(candidate)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _month_key(value: datetime) -> str:
    return f"{value.year:04d}-{value.month:02d}"


def _day_key(value: datetime) -> str:
    return value.strftime("%Y-%m-%d")


def _event_entry(event: dict, start: datetime) -> dict:
    return {
        "kind": "event",
        "id": event["id"],
        "title": event["title"],
        "start": event["start"],
        "end": event["end"],
        "day": _day_key(start),
        "location": event["location"] or None,
        "source_title": event["source_title"],
        "source_url": event["source_url"] or event["url"] or None,
    }


def _month_grid(year: int, month: int) -> list[dict]:
    """Monday-first grid covering the month, with leading/trailing padding days."""
    first = datetime(year, month, 1, tzinfo=timezone.utc)
    days_in_month = calendar_module.monthrange(year, month)[1]
    offset = first.weekday()  # Monday == 0
    grid_start = first - timedelta(days=offset)
    cells: list[dict] = []
    for index in range(42):
        day = grid_start + timedelta(days=index)
        cells.append(
            {
                "date": _day_key(day),
                "day": day.day,
                "in_month": day.month == month and day.year == year,
            }
        )
    return cells


def build_calendar_workspace(
    repo: Repository,
    user_id: int,
    month: str | None,
    now: datetime | None = None,
    mock: bool = False,
) -> dict:
    current = now or datetime.now(timezone.utc)
    if month:
        year, month_number = parse_month(month)
    else:
        year, month_number = current.year, current.month
    month_value = f"{year:04d}-{month_number:02d}"

    events = repo.list_events(user_id)
    dated: list[tuple[dict, datetime]] = []
    unscheduled: list[dict] = []
    for event in events:
        start = _parse_datetime(event["start"])
        if start is None:
            unscheduled.append(
                {
                    "kind": "event",
                    "id": event["id"],
                    "title": event["title"],
                    "start": event["start"],
                    "end": event["end"],
                    "note": "The stored start time could not be read as an ISO date, so this event is not placed on a day.",
                }
            )
            continue
        dated.append((event, start))

    events_in_month = sorted(
        (
            _event_entry(event, start)
            for event, start in dated
            if start.year == year and start.month == month_number
        ),
        key=lambda entry: (entry["start"], entry["id"]),
    )

    upcoming = sorted(
        (_event_entry(event, start) for event, start in dated if start >= current),
        key=lambda entry: (entry["start"], entry["id"]),
    )[:AGENDA_LIMIT]
    past = sorted(
        ((event, start) for event, start in dated if start < current),
        key=lambda pair: (pair[1], pair[0]["id"]),
        reverse=True,
    )

    learning_plans: list[dict] = []
    for item in repo.list_roadmap_items(user_id):
        if item["done"]:
            continue
        learning_plans.append(
            {
                "kind": "roadmap",
                "id": item["id"],
                "title": item["title"],
                "state": "open",
                "state_label": "Open roadmap action",
                "href": "/roadmap",
                "source_title": item["source_title"],
                "source_url": item["source_url"],
                "due": None,
                "note": "No due date recorded.",
            }
        )
    for record in repo.list_action_engagements(user_id):
        action = find_action(record["action_id"])
        spec = type_spec(record["action_type"])
        if record["state"] == spec["done_state"]:
            continue
        learning_plans.append(
            {
                "kind": "action",
                "id": record["action_id"],
                "title": action.title if action is not None else record["action_id"],
                "state": record["state"],
                "state_label": state_label(record["state"]),
                "href": "/actions",
                "source_title": action.source_title if action is not None else None,
                "source_url": action.url if action is not None else None,
                "due": None,
                "note": "No due date recorded.",
            }
        )

    history: list[dict] = []
    for event, start in past:
        history.append(
            {
                "kind": "event",
                "id": f"event-{event['id']}",
                "title": event["title"],
                "detail": f"Held on {_day_key(start)}"
                + (f" · {event['location']}" if event["location"] else ""),
                "occurred_at": event["start"],
                "href": "/calendar",
                "source_title": event["source_title"],
                "source_url": event["source_url"] or event["url"] or None,
            }
        )
    for item in repo.list_roadmap_items(user_id):
        if item["done"] and item["completed_at"]:
            history.append(
                {
                    "kind": "roadmap_completion",
                    "id": f"roadmap-{item['id']}",
                    "title": item["title"],
                    "detail": "Roadmap action completed",
                    "occurred_at": item["completed_at"],
                    "href": "/roadmap",
                    "source_title": item["source_title"],
                    "source_url": item["source_url"],
                }
            )
    for record in repo.list_action_engagements(user_id):
        action = find_action(record["action_id"])
        spec = type_spec(record["action_type"])
        if record["state"] != spec["done_state"]:
            continue
        history.append(
            {
                "kind": "action_completion",
                "id": f"action-{record['action_id']}",
                "title": action.title if action is not None else record["action_id"],
                "detail": f"{state_label(record['state'])} · tracked action",
                "occurred_at": record["updated_at"],
                "href": "/actions",
                "source_title": action.source_title if action is not None else None,
                "source_url": action.url if action is not None else None,
            }
        )
    for session in repo.list_diagnostic_sessions(user_id):
        if session["status"] == "completed" and session["completed_at"]:
            history.append(
                {
                    "kind": "diagnostic_completion",
                    "id": f"diagnostic-{session['id']}",
                    "title": (
                        "Career discovery diagnostic completed"
                        if session["mode"] == "career_discovery"
                        else "Goal diagnostic completed"
                    ),
                    "detail": f"Session #{session['id']}",
                    "occurred_at": session["completed_at"],
                    "href": "/resume",
                    "source_title": None,
                    "source_url": None,
                }
            )

    history.sort(key=lambda entry: (entry["occurred_at"] or "", entry["id"]), reverse=True)
    history_total = len(history)

    months = sorted({_month_key(start) for _, start in dated}, reverse=True)
    if month_value not in months:
        months.insert(0, month_value)

    previous_index = (year, month_number - 1) if month_number > 1 else (year - 1, 12)
    next_index = (year, month_number + 1) if month_number < 12 else (year + 1, 1)

    return {
        "month": {
            "value": month_value,
            "label": f"{calendar_module.month_name[month_number]} {year}",
            "days_in_month": calendar_module.monthrange(year, month_number)[1],
            "grid": _month_grid(year, month_number),
            "previous": f"{previous_index[0]:04d}-{previous_index[1]:02d}",
            "next": f"{next_index[0]:04d}-{next_index[1]:02d}",
        },
        "months": months[:24],
        "events_in_month": events_in_month,
        "agenda": upcoming,
        "learning_plans": learning_plans,
        "history": history[:HISTORY_LIMIT],
        "unscheduled": unscheduled,
        "counts": {
            "events_total": len(dated),
            "events_in_month": len(events_in_month),
            "upcoming": len(upcoming),
            "learning_plans": len(learning_plans),
            "history": history_total,
            "unscheduled": len(unscheduled),
        },
        "notes": NOTES,
        "mock": mock,
    }
