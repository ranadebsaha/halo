"""Task 20 unified activity: one chronological history and reviewable
profile-update suggestions, both derived from persisted, user-scoped evidence.

Two rules:

1. The timeline is a read. Every entry comes from a record the user actually
   stored — diagnostic sessions, legacy practice attempts, applications, saved
   events, roadmap items, development-action engagement, and profile reviews.
   Nothing is inferred, back-filled, or invented, and the endpoint never calls a
   provider.
2. A suggestion is a proposal, never an edit. It is derived from completed or
   attended evidence and names the exact thing the user finished, so it can
   never fabricate a skill. It also dedupes against the reviewed profile: if the
   value is already recorded, no suggestion appears. The only thing persisted is
   the user's explicit dismissal — accepting is done by the user in the profile
   editor, which is the only path that writes reviewed data.
"""

from __future__ import annotations

from ..db.repository import Repository
from .development_actions import find_action, state_label, type_spec

TIMELINE_LIMIT = 200

KIND_LABELS: dict[str, str] = {
    "diagnostic": "Diagnostic",
    "practice_attempt": "Practice attempt",
    "application": "Application",
    "event": "Event",
    "learning": "Learning",
    "practice": "Practice",
    "project": "Project",
    "competition": "Competition",
    "roadmap": "Roadmap",
    "profile": "Profile",
}

# Which timeline kind an action type produces, and which profile section a
# completed action may justify adding. Both are explicit maps so a new type
# still renders an honest fallback instead of guessed behaviour.
_KIND_BY_ACTION_TYPE: dict[str, str] = {
    "event": "event",
    "community": "event",
    "contest": "competition",
    "competition": "competition",
    "practice_problem": "practice",
    "project": "project",
}

_FIELD_BY_ACTION_TYPE: dict[str, str] = {
    "project": "projects",
}

FIELD_LABELS: dict[str, str] = {
    "projects": "Projects",
    "achievements": "Achievements",
}

SUGGESTION_REASON = (
    "You recorded this as finished in your tracked actions. Adding it to your profile is "
    "your decision — nothing here edits your record."
)


def _entry(
    entry_id: str,
    kind: str,
    title: str,
    occurred_at: str,
    detail: str,
    href: str,
    source_title: str | None = None,
    source_url: str | None = None,
) -> dict:
    return {
        "id": entry_id,
        "kind": kind,
        "kind_label": KIND_LABELS.get(kind, f"{kind.replace('_', ' ').title()} (custom activity kind)"),
        "title": title,
        "detail": detail,
        "occurred_at": occurred_at,
        "href": href,
        "source_title": source_title,
        "source_url": source_url,
    }


def _mode_label(mode: str) -> str:
    return "Career discovery" if mode == "career_discovery" else "Goal"


def _timeline(repo: Repository, user_id: int) -> tuple[list[dict], int]:
    entries: list[dict] = []

    for session in repo.list_diagnostic_sessions(user_id):
        entries.append(
            _entry(
                f"diagnostic-{session['id']}-started",
                "diagnostic",
                f"{_mode_label(session['mode'])} diagnostic started",
                session["started_at"],
                f"Session #{session['id']}"
                + (f" · target role: {session['target_role']}" if session["target_role"] else ""),
                "/resume",
            )
        )
        if session["status"] == "completed" and session["completed_at"]:
            entries.append(
                _entry(
                    f"diagnostic-{session['id']}-completed",
                    "diagnostic",
                    f"{_mode_label(session['mode'])} diagnostic completed",
                    session["completed_at"],
                    "Dimension feedback recorded with quoted evidence."
                    + (f" Confirmed goal: {session['confirmed_goal']}." if session["confirmed_goal"] else ""),
                    "/resume",
                )
            )

    for attempt in repo.list_diagnostic_attempts(user_id):
        entries.append(
            _entry(
                f"attempt-{attempt['id']}",
                "practice_attempt",
                f"Practice questionnaire for {attempt['role']}",
                attempt["created_at"],
                f"{len(attempt['answers'])} answers recorded.",
                "/resume",
            )
        )

    for app in repo.list_applications(user_id):
        entries.append(
            _entry(
                f"application-{app['id']}",
                "application",
                app["title"],
                app["created_at"],
                f"{app['organization']} · recorded status: {app['status']}"
                + (f" · {app['date']}" if app["date"] else ""),
                "/activity",
                source_title=None,
                source_url=app["url"] or None,
            )
        )

    for event in repo.list_events(user_id):
        entries.append(
            _entry(
                f"event-{event['id']}",
                "event",
                event["title"],
                event["created_at"],
                f"Scheduled {event['start']}"
                + (f" · {event['location']}" if event["location"] else "")
                + " · saved by you",
                "/calendar",
                source_title=event["source_title"],
                source_url=event["source_url"] or event["url"] or None,
            )
        )

    for item in repo.list_roadmap_items(user_id):
        entries.append(
            _entry(
                f"roadmap-{item['id']}-added",
                "roadmap",
                item["title"],
                item["created_at"],
                "Roadmap action added"
                + (f" · source: {item['source_title']}" if item["source_title"] else " · no source recorded"),
                "/roadmap",
                source_title=item["source_title"],
                source_url=item["source_url"],
            )
        )
        if item["done"] and item["completed_at"]:
            entries.append(
                _entry(
                    f"roadmap-{item['id']}-completed",
                    "roadmap",
                    item["title"],
                    item["completed_at"],
                    "Roadmap action completed",
                    "/roadmap",
                    source_title=item["source_title"],
                    source_url=item["source_url"],
                )
            )

    for record in repo.list_action_engagements(user_id):
        action = find_action(record["action_id"])
        kind = _KIND_BY_ACTION_TYPE.get(record["action_type"], "learning")
        title = action.title if action is not None else record["action_id"]
        label = state_label(record["state"])
        detail = (
            f"{label} · {action.publisher}" if action is not None else f"{label} · source unavailable"
        )
        entries.append(
            _entry(
                f"engagement-{record['action_id']}-saved",
                kind,
                title,
                record["created_at"],
                f"{type_spec(record['action_type'])['label']} saved",
                "/actions",
                source_title=action.source_title if action is not None else None,
                source_url=action.url if action is not None else None,
            )
        )
        if record["updated_at"] != record["created_at"]:
            entries.append(
                _entry(
                    f"engagement-{record['action_id']}-{record['state']}",
                    kind,
                    title,
                    record["updated_at"],
                    detail + (f" · note: {record['note']}" if record["note"] else ""),
                    "/actions",
                    source_title=action.source_title if action is not None else None,
                    source_url=action.url if action is not None else None,
                )
            )
    profile = repo.get_reviewed_profile(user_id)
    if profile["reviewed_at"]:
        counts = {
            "education": len(profile["education"]),
            "experience": len(profile["experience"]),
            "skills": len(profile["skills"]),
            "projects": len(profile["projects"]),
        }
        entries.append(
            _entry(
                "profile-reviewed",
                "profile",
                "Reviewed profile saved",
                profile["reviewed_at"],
                " · ".join(f"{name}: {count}" for name, count in counts.items()),
                "/profile",
            )
        )

    entries.sort(key=lambda entry: (entry["occurred_at"] or "", entry["id"]), reverse=True)
    total = len(entries)
    return entries[:TIMELINE_LIMIT], total


def _normalise(value: str) -> str:
    return " ".join(value.lower().split())


def _recorded_values(profile: dict) -> set[str]:
    recorded: set[str] = set()
    for entry in profile["projects"]:
        recorded.add(_normalise(entry.get("title") or ""))
    for entry in profile["achievements"]:
        recorded.add(_normalise(entry.get("title") or ""))
    for entry in profile["certifications"]:
        recorded.add(_normalise(entry.get("title") or ""))
    for entry in profile["skills"]:
        recorded.add(_normalise(entry.get("value") or ""))
    recorded.discard("")
    return recorded


def _derive_suggestions(repo: Repository, user_id: int) -> list[dict]:
    """Suggestions come only from evidence the user finished, deduped against the
    reviewed profile. The same title is proposed once, with its newest record."""
    profile = repo.get_reviewed_profile(user_id)
    recorded = _recorded_values(profile)
    suggestions: dict[str, dict] = {}

    for record in repo.list_action_engagements(user_id):
        action = find_action(record["action_id"])
        spec = type_spec(record["action_type"])
        if record["state"] != spec["done_state"]:
            continue
        title = action.title if action is not None else record["action_id"]
        if _normalise(title) in recorded:
            continue
        field = _FIELD_BY_ACTION_TYPE.get(record["action_type"], "achievements")
        suggestion_id = f"action-{record['action_id']}"
        suggestions[suggestion_id] = {
            "id": suggestion_id,
            "field": field,
            "field_label": FIELD_LABELS[field],
            "proposed_value": title,
            "evidence": f"{state_label(record['state'])} in your tracked actions",
            "occurred_at": record["updated_at"],
            "reason": SUGGESTION_REASON,
            "source_title": action.source_title if action is not None else None,
            "source_url": action.url if action is not None else None,
            "origin": "development_action",
        }

    for item in repo.list_roadmap_items(user_id):
        if not item["done"] or not item["completed_at"]:
            continue
        if _normalise(item["title"]) in recorded:
            continue
        suggestion_id = f"roadmap-{item['id']}"
        suggestions[suggestion_id] = {
            "id": suggestion_id,
            "field": "achievements",
            "field_label": FIELD_LABELS["achievements"],
            "proposed_value": item["title"],
            "evidence": "Completed in your roadmap",
            "occurred_at": item["completed_at"],
            "reason": SUGGESTION_REASON,
            "source_title": item["source_title"],
            "source_url": item["source_url"],
            "origin": "roadmap",
        }

    return sorted(suggestions.values(), key=lambda entry: (entry["occurred_at"] or "", entry["id"]), reverse=True)


def build_activity(repo: Repository, user_id: int, mock: bool) -> dict:
    entries, total = _timeline(repo, user_id)
    derived = _derive_suggestions(repo, user_id)
    dismissed = {record["suggestion_id"] for record in repo.list_profile_suggestion_dismissals(user_id)}
    visible = [suggestion for suggestion in derived if suggestion["id"] not in dismissed]

    by_kind: dict[str, int] = {}
    for entry in entries:
        by_kind[entry["kind"]] = by_kind.get(entry["kind"], 0) + 1

    return {
        "entries": entries,
        "timeline_total": total,
        "timeline_limit": TIMELINE_LIMIT,
        "by_kind": by_kind,
        "suggestions": visible,
        "suggestions_dismissed": len(derived) - len(visible),
        "suggestions_note": (
            "Suggestions are proposals derived from what you recorded as finished. Accepting one "
            "happens in the profile editor; nothing is added to your record automatically."
        ),
        "profile_reviewed_at": repo.get_reviewed_profile(user_id)["reviewed_at"],
        "mock": mock,
    }


def suggestion_ids(repo: Repository, user_id: int) -> set[str]:
    """Every currently derivable suggestion id, dismissed or not."""
    return {suggestion["id"] for suggestion in _derive_suggestions(repo, user_id)}
