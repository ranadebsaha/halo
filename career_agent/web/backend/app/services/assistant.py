"""Task 21 assistant context: the server assembles the minimum trusted context.

The browser sends the conversation only. Everything the assistant is allowed to
know about the candidate is built here from the same persisted career map the
workspace already renders — reviewed profile summary, confirmed goal, the latest
completed diagnostic's dimension levels, recorded evidence gaps, the one next
action, and tracked progress. The block is bounded, contains no URLs (so nothing
can be cited that the user never stored), and lists which sources it used so the
UI can show exactly that.

Durable cross-session memory is deliberately absent: this is per-request context,
and the only conversation memory remains the bounded in-page replay inside
services/inference.py.
"""

from __future__ import annotations

from ..db.repository import Repository
from .career_map import build_career_map

MAX_CONTEXT_CHARS = 1800
MAX_SKILLS = 15

# Sources that count as candidate evidence the assistant can personalise from.
EVIDENCE_SOURCES = frozenset({"reviewed_profile", "goal", "diagnostic"})

NO_EVIDENCE_NOTE = (
    "No reviewed profile, goal, or diagnostic evidence is on record for this user. "
    "Answer only from the conversation and state that you need their profile to personalise."
)

CONTEXT_NOTE = (
    "Assembled for this request only from your persisted career map. The conversation itself is not "
    "saved: refreshing or leaving the page clears it."
)


def build_trusted_context(repo: Repository, user_id: int) -> dict:
    career_map = build_career_map(repo, user_id, mock=False)
    lines: list[str] = []
    sources: list[str] = []

    profile = career_map["profile_summary"]
    if career_map["profile_reviewed"]:
        bits: list[str] = []
        if profile["full_name"]:
            bits.append(profile["full_name"])
        if profile["experience_level"]:
            bits.append(f"{profile['experience_level']} experience level")
        if profile["work_mode"]:
            bits.append(f"{profile['work_mode']} work mode")
        if profile["location"]:
            bits.append(f"based in {profile['location']}")
        if profile["skills"]:
            bits.append("skills: " + ", ".join(profile["skills"][:MAX_SKILLS]))
        if bits:
            lines.append("Reviewed profile: " + "; ".join(bits) + ".")
            sources.append("reviewed_profile")

    goal = career_map["goal"]
    if goal is not None:
        lines.append(f"Career goal: {goal['value']}.")
        sources.append("goal")

    completed = [session for session in career_map["diagnostics"] if session["status"] == "completed"]
    if completed:
        latest = max(completed, key=lambda session: session["id"])
        dimensions = latest["dimensions"] or []
        if dimensions:
            described = ", ".join(
                f"{dimension['label']} {dimension['level'].replace('_', ' ')}" for dimension in dimensions
            )
            lines.append(f"Latest diagnostic evidence (session #{latest['id']}): {described}.")
            sources.append("diagnostic")

    gaps = career_map["gaps"]
    if gaps:
        labels = sorted({gap["label"] for gap in gaps})
        lines.append("Recorded evidence gaps: " + ", ".join(labels) + ".")
        sources.append("gaps")

    next_action = career_map["next_action"]
    if next_action:
        lines.append(f"Next recorded action: {next_action['label']}.")
        sources.append("next_action")

    progress = career_map["progress"]
    if progress["roadmap_total"] or progress["applications_total"] or progress["events_total"]:
        lines.append(
            "Tracked progress: "
            f"{progress['roadmap_done']} of {progress['roadmap_total']} roadmap actions completed; "
            f"{progress['applications_total']} application records; {progress['events_total']} saved events."
        )
        sources.append("progress")

    text = " ".join(lines)
    truncated = False
    if not (EVIDENCE_SOURCES & set(sources)):
        # No candidate evidence yet: say so plainly, then keep whatever derived
        # next step is on record rather than pretending to personalise.
        text = f"{NO_EVIDENCE_NOTE} {text}".strip()
    elif len(text) > MAX_CONTEXT_CHARS:
        text = text[: MAX_CONTEXT_CHARS - 1].rstrip() + "…"
        truncated = True

    return {
        "text": text,
        "sources": sources,
        "chars": len(text),
        "max_chars": MAX_CONTEXT_CHARS,
        "truncated": truncated,
        # A derived next action exists for every account, so "available" reports
        # whether there is candidate evidence to personalise from, not whether a
        # next step could be named.
        "available": bool(EVIDENCE_SOURCES & set(sources)),
        "note": CONTEXT_NOTE,
    }
