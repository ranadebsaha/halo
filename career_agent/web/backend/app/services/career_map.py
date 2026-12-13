"""Task 18 career map: server-side derivation of the whole map state from
persisted, user-scoped evidence only.

Nothing here is invented: the current stage, confirmed goal, gaps, actions,
progress, recommendations, and the single next action are all computed from the
reviewed profile, diagnostic sessions/results, roadmap items, and activity
records the user actually stored. Progress is checklist/activity counts — never
a readiness score, hiring likelihood, or aptitude claim. Recommendations are
only the ranked career paths already recorded in a completed discovery session,
attributed to that session.

This is a pure read of persisted data: it never calls a provider, so it behaves
identically in mock and live mode (the response only carries the honest mock
flag for the badge).
"""

from __future__ import annotations

import json

from ..db.repository import Repository

STAGES: list[dict] = [
    {"key": "profile", "label": "Profile", "description": "Reviewed profile on record"},
    {"key": "goal", "label": "Goal", "description": "Confirmed or saved career goal"},
    {"key": "diagnostic", "label": "Diagnostic", "description": "Completed adaptive diagnostic"},
    {"key": "plan", "label": "Plan", "description": "Roadmap actions on record"},
    {"key": "activity", "label": "Activity", "description": "Applications, events, triage, drafts"},
]

PROGRESS_NOTE = (
    "Checklist and activity counts only — not a readiness score, hiring "
    "likelihood, job guarantee, or measure of real skill."
)

MAX_GAPS = 10


def _session_summary(session: dict) -> dict:
    summary = {
        "id": session["id"],
        "mode": session["mode"],
        "status": session["status"],
        "target_role": session["target_role"],
        "started_at": session["started_at"],
        "completed_at": session["completed_at"],
        "confirmed_goal": session["confirmed_goal"],
        "dimensions": None,
        "career_paths": None,
    }
    if session["status"] == "completed" and session["result_json"]:
        result = json.loads(session["result_json"])
        summary["dimensions"] = [
            {"key": d["key"], "label": d["label"], "level": d["level"]} for d in result.get("dimensions", [])
        ]
        if result.get("mode") == "career_discovery":
            summary["career_paths"] = result.get("career_paths")
    return summary


def build_career_map(repo: Repository, user_id: int, mock: bool) -> dict:
    profile = repo.get_reviewed_profile(user_id)
    targets = repo.list_targets(user_id)
    sessions = repo.list_diagnostic_sessions(user_id)
    roadmap = repo.list_roadmap_items(user_id)
    applications = repo.list_applications(user_id)
    events = repo.list_events(user_id)
    opportunities = repo.list_opportunities(user_id)
    mail_triage = repo.list_mail_triage(user_id)
    social_drafts = repo.list_social_drafts(user_id)

    profile_reviewed = profile["reviewed_at"] is not None

    # Confirmed goal: a discovery session's explicit confirmation wins, then the
    # reviewed profile goal, then the first saved target role — each labelled
    # with its recorded source.
    confirmed = next((s["confirmed_goal"] for s in reversed(sessions) if s["confirmed_goal"]), None)
    target_roles = [t["value"] for t in targets if t["kind"] == "role"]
    profile_goal = (profile["goal"] or "").strip() or None
    if confirmed:
        goal = {"value": confirmed, "source": "confirmed_diagnostic"}
    elif profile_goal:
        goal = {"value": profile_goal, "source": "profile"}
    elif target_roles:
        goal = {"value": target_roles[0], "source": "target"}
    else:
        goal = None

    completed = [s for s in sessions if s["status"] == "completed"]
    has_activity = bool(applications or events or opportunities or mail_triage or social_drafts)
    stage_done = {
        "profile": profile_reviewed,
        "goal": goal is not None,
        "diagnostic": len(completed) > 0,
        "plan": len(roadmap) > 0,
        "activity": has_activity,
    }
    order = [s["key"] for s in STAGES]
    current_stage = next((key for key in order if not stage_done[key]), "activity")

    # Evidence-linked gaps: only dimensions a completed session recorded as not
    # fully evidenced. Each gap names the session it came from.
    gaps: list[dict] = []
    for session in sorted(completed, key=lambda s: s["id"]):
        if not session["result_json"]:
            continue
        result = json.loads(session["result_json"])
        for dimension in result.get("dimensions", []):
            if dimension["level"] == "evidenced":
                continue
            gaps.append(
                {
                    "id": f"session-{session['id']}-{dimension['key']}",
                    "session_id": session["id"],
                    "mode": session["mode"],
                    "dimension_key": dimension["key"],
                    "label": dimension["label"],
                    "level": dimension["level"],
                    "note": (
                        f"Diagnostic session #{session['id']} recorded no fully detailed answer "
                        f"for \"{dimension['label']}\"."
                    ),
                }
            )
            if len(gaps) >= MAX_GAPS:
                break
        if len(gaps) >= MAX_GAPS:
            break

    actions = [
        {
            "id": item["id"],
            "title": item["title"],
            "done": bool(item["done"]),
            "completed_at": item["completed_at"],
            "created_at": item["created_at"],
            "source_title": item["source_title"],
            "source_url": item["source_url"],
        }
        for item in roadmap
    ]

    # Recommendations: only career paths already ranked and persisted by a
    # completed career_discovery session, attributed to that session.
    recommendations: list[dict] = []
    discovery = [s for s in completed if s["mode"] == "career_discovery" and s["result_json"]]
    if discovery:
        latest = max(discovery, key=lambda s: s["id"])
        result = json.loads(latest["result_json"])
        for path in result.get("career_paths") or []:
            recommendations.append(
                {
                    "kind": "career_path",
                    "session_id": latest["id"],
                    "rank": path["rank"],
                    "id": path["id"],
                    "family": path["family"],
                    "why": path["why"],
                    "evidence_gaps": path["evidence_gaps"],
                    "confirmed": goal is not None and goal["source"] == "confirmed_diagnostic" and path["family"] == goal["value"],
                }
            )

    roadmap_done = sum(1 for item in roadmap if item["done"])
    by_status: dict[str, int] = {}
    for app in applications:
        by_status[app["status"]] = by_status.get(app["status"], 0) + 1

    # One deterministic next action, in workflow order: profile -> goal ->
    # diagnostic -> jobs matched to the goal -> preparation plan -> activity.
    if not profile_reviewed:
        next_action = {"label": "Review your profile in setup", "href": "/onboarding", "reason": "A reviewed profile is required before everything else."}
    elif goal is None:
        next_action = {"label": "Set a target role or start career discovery", "href": "/targets", "reason": "No goal is on record yet."}
    elif not completed:
        next_action = {"label": "Run the adaptive diagnostic", "href": "/resume", "reason": "No diagnostic session is completed yet."}
    else:
        next_roadmap = next((item for item in roadmap if not item["done"]), None)
        if next_roadmap is not None:
            next_action = {"label": f"Complete roadmap action: {next_roadmap['title']}", "href": "/roadmap", "reason": "The first incomplete roadmap action is the next step."}
        elif not roadmap and not applications:
            # The story's next step after a confirmed goal and diagnostic is
            # the matched jobs and the preparation plan — never an empty
            # activity tracker the user must fill in by hand first.
            next_action = {"label": "See jobs matched to your goal and build your plan", "href": "/jobs", "reason": "Your goal and diagnostic are on record. Start from the suggested roles, check a job description, and prepare."}
        elif not roadmap:
            next_action = {"label": "Build your preparation plan", "href": "/actions", "reason": "No roadmap actions are saved yet. Pick preparation actions for your goal."}
        else:
            next_action = {"label": "Review your activity tracker", "href": "/activity", "reason": "Profile, goal, diagnostic, and roadmap evidence are all on record."}

    return {
        "profile_reviewed": profile_reviewed,
        "reviewed_at": profile["reviewed_at"],
        "profile_summary": {
            "full_name": profile["full_name"],
            "location": profile["location"],
            "experience_level": profile["experience_level"],
            "work_mode": profile["work_mode"],
            "skills": [s["value"] for s in profile["skills"]],
            "target_roles": target_roles,
            "target_companies": [t["value"] for t in targets if t["kind"] == "company"],
        },
        "goal": goal,
        "stages": [
            {**stage, "done": stage_done[stage["key"]], "current": stage["key"] == current_stage}
            for stage in STAGES
        ],
        "current_stage": current_stage,
        "diagnostics": [_session_summary(s) for s in sessions],
        "gaps": gaps,
        "actions": actions,
        "progress": {
            "roadmap_done": roadmap_done,
            "roadmap_total": len(roadmap),
            "diagnostics_completed": len(completed),
            "diagnostics_total": len(sessions),
            "applications_total": len(applications),
            "applications_by_status": by_status,
            "events_total": len(events),
            "open_opportunities": sum(1 for o in opportunities if o["status"] != "closed"),
            "note": PROGRESS_NOTE,
        },
        "recommendations": recommendations,
        "activity": {
            "applications": [
                {"id": a["id"], "title": a["title"], "organization": a["organization"], "status": a["status"], "date": a["date"], "url": a["url"]}
                for a in applications
            ],
            "events": [
                {"id": e["id"], "title": e["title"], "start": e["start"], "source_title": e["source_title"], "source_url": e["source_url"]}
                for e in events
            ],
            "opportunities_open": [
                {"id": o["id"], "title": o["title"], "organization": o["organization"], "kind": o["kind"], "source_title": o["source_title"], "source_url": o["source_url"]}
                for o in opportunities
                if o["status"] != "closed"
            ],
            "mail_triage_total": len(mail_triage),
            "social_drafts_total": len(social_drafts),
        },
        "next_action": next_action,
        "empty": {
            "profile": not profile_reviewed,
            "goal": goal is None,
            "diagnostic": not completed,
            "roadmap": not roadmap,
            "activity": not has_activity,
        },
        "mock": mock,
    }
