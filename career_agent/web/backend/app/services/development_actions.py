"""Task 19 grounded development actions: the extensible action taxonomy, the
reviewed fixture catalog, and the catalog read/engagement services.

Three rules hold this module together:

1. Extensible taxonomy, not a fixed product. `ACTION_TYPE_REGISTRY` declares
   each type's label and the engagement states that type offers (learning and
   practice "save -> in progress -> completed", events "save -> attending ->
   attended", competitions "save -> participating -> participated"). A type the
   registry does not know still works: it gets a default engagement set and an
   honest fallback label, so adding a type never needs a migration or a UI
   redesign.
2. No invented resource. Every catalog item is a `DevelopmentAction`, which
   requires an exact title, its publisher, a source label, and a canonical
   HTTPS destination plus the expected outcome and the recorded gap it
   addresses. The catalog is validated at import, so a malformed item fails
   loudly instead of reaching a user.
3. Fixtures are labelled fixtures. Live discovery (collecting jobs, courses,
   events, competitions from a provider) is not implemented: no collection
   provider, budget, provenance review, or terms approval is on record. Every
   payload carries that statement, and every item is marked as a reviewed local
   fixture rather than a live search result.

Progress here is engagement state on a catalog item. It is never a readiness
score, hiring likelihood, or aptitude claim.
"""

from __future__ import annotations

from ..db.repository import Repository
from ..development_action_schemas import DevelopmentAction

# Engagement states a type can offer. A state outside this map is still stored
# and rendered with a derived label (the honest fallback), so the vocabulary can
# grow without a migration.
ENGAGEMENT_LABELS: dict[str, str] = {
    "saved": "Saved",
    "in_progress": "In progress",
    "completed": "Completed",
    "attending": "Attending",
    "attended": "Attended",
    "participating": "Participating",
    "participated": "Participated",
}

_LEARNING_STATES: tuple[str, ...] = ("saved", "in_progress", "completed")
_ATTENDANCE_STATES: tuple[str, ...] = ("saved", "attending", "attended")
_PARTICIPATION_STATES: tuple[str, ...] = ("saved", "participating", "participated")

# The default a type the registry does not declare receives.
DEFAULT_ENGAGEMENT_STATES: tuple[str, ...] = _LEARNING_STATES
DEFAULT_DONE_STATE = "completed"

ACTION_TYPE_REGISTRY: dict[str, dict] = {
    "course": {"label": "Course", "states": _LEARNING_STATES, "done_state": "completed"},
    "video": {"label": "Video", "states": _LEARNING_STATES, "done_state": "completed"},
    "documentation": {"label": "Documentation", "states": _LEARNING_STATES, "done_state": "completed"},
    "practice_problem": {"label": "Practice problem", "states": _LEARNING_STATES, "done_state": "completed"},
    "research_paper": {"label": "Research paper", "states": _LEARNING_STATES, "done_state": "completed"},
    "project": {"label": "Project exercise", "states": _LEARNING_STATES, "done_state": "completed"},
    "assessment": {"label": "Interview or group practice", "states": _LEARNING_STATES, "done_state": "completed"},
    "event": {"label": "Event", "states": _ATTENDANCE_STATES, "done_state": "attended"},
    "contest": {"label": "Coding contest", "states": _PARTICIPATION_STATES, "done_state": "participated"},
    "competition": {"label": "Competition", "states": _PARTICIPATION_STATES, "done_state": "participated"},
    "community": {"label": "Community session", "states": _ATTENDANCE_STATES, "done_state": "attended"},
    "other": {"label": "Other action", "states": _LEARNING_STATES, "done_state": "completed"},
}

DISCOVERY_STATUS: dict = {
    "available": False,
    "reason": (
        "Live discovery is not enabled: no collection provider, per-run budget, provenance "
        "review, or terms approval is on record. The catalog below is a reviewed local fixture "
        "set, not a live search result."
    ),
}

PROGRESS_NOTE = (
    "Engagement states are your own tracked records — not a readiness score, hiring likelihood, "
    "or measure of real skill."
)


# ---------------------------------------------------------------------------
# Reviewed fixture catalog. Every entry is a real, public, canonical page whose
# publisher is named. Verified once when added; no item exists without a source.
# ---------------------------------------------------------------------------

_FIXTURES: list[dict] = [
    {
        "id": "cs50x-introduction",
        "action_type": "course",
        "title": "CS50x: Introduction to Computer Science",
        "publisher": "Harvard University (CS50)",
        "source_title": "CS50x — Harvard University official course site",
        "url": "https://cs50.harvard.edu/x/",
        "expected_outcome": (
            "Working command of algorithms, data structures, memory, and web basics, plus graded "
            "problem sets and a final project you can show as evidence."
        ),
        "gap": "technical_depth",
        "gap_reason": (
            "A diagnostic gap in technical depth is addressed by a structured course whose "
            "assessments produce demonstrable work rather than a certificate alone."
        ),
        "language": "English",
        "difficulty": "beginner",
        "duration_minutes": 12000,
        "duration_note": "Estimated for the whole course path; a single problem set is 2–10 hours.",
        "mode": "online",
        "location": None,
    },
    {
        "id": "python-tutorial",
        "action_type": "documentation",
        "title": "The Python Tutorial",
        "publisher": "Python Software Foundation",
        "source_title": "Python 3 documentation — official tutorial",
        "url": "https://docs.python.org/3/tutorial/",
        "expected_outcome": (
            "Ability to read and write small Python programs with data structures, modules, "
            "errors, and standard-library tooling."
        ),
        "gap": "technical_depth",
        "gap_reason": (
            "The cheapest first step for a language gap: the vendor's own tutorial, which you "
            "can practise against immediately."
        ),
        "language": "English",
        "difficulty": "beginner",
        "duration_minutes": 600,
        "duration_note": "Estimated for the whole tutorial with the exercises typed out.",
        "mode": "online",
        "location": None,
    },
    {
        "id": "roadmap-backend",
        "action_type": "documentation",
        "title": "Backend Developer Roadmap",
        "publisher": "roadmap.sh",
        "source_title": "roadmap.sh — Backend Developer roadmap",
        "url": "https://roadmap.sh/backend",
        "expected_outcome": (
            "A topic map you can turn into your own ordered study plan, with the backend areas "
            "you have not covered yet named explicitly."
        ),
        "gap": "planning",
        "gap_reason": (
            "A gap in planning is addressed by an external topic map: it shows the scope of the "
            "role so your next actions stop being guesses."
        ),
        "language": "English",
        "difficulty": "beginner",
        "duration_minutes": 240,
        "duration_note": "Estimated to read the map and annotate your own gaps.",
        "mode": "online",
        "location": None,
    },
    {
        "id": "threeblueonebrown-neural-networks",
        "action_type": "video",
        "title": "But what is a neural network? — Deep Learning, chapter 1",
        "publisher": "3Blue1Brown",
        "source_title": "3Blue1Brown — Deep Learning series, chapter 1",
        "url": "https://www.youtube.com/watch?v=aircAruvnKk",
        "expected_outcome": (
            "An intuition for what a network learns and why weights are updated, before you "
            "touch a framework."
        ),
        "gap": "technical_depth",
        "gap_reason": (
            "A single exact video is the smallest useful step when a conceptual gap blocks the "
            "practical work."
        ),
        "language": "English",
        "difficulty": "beginner",
        "duration_minutes": 19,
        "duration_note": None,
        "mode": "online",
        "location": None,
    },
    {
        "id": "leetcode-two-sum",
        "action_type": "practice_problem",
        "title": "Two Sum",
        "publisher": "LeetCode",
        "source_title": "LeetCode — problem 1, Two Sum",
        "url": "https://leetcode.com/problems/two-sum/",
        "expected_outcome": (
            "One solved problem with a running submission and a stated time/space complexity, "
            "which is the unit of evidence for practice gaps."
        ),
        "gap": "problem_solving",
        "gap_reason": (
            "A problem-solving gap needs solved problems, not courses: this is the smallest "
            "exact, verifiable practice item."
        ),
        "language": "English",
        "difficulty": "beginner",
        "duration_minutes": 20,
        "duration_note": None,
        "mode": "online",
        "location": None,
    },
    {
        "id": "codeforces-contests",
        "action_type": "contest",
        "title": "Codeforces contests",
        "publisher": "Codeforces",
        "source_title": "Codeforces — official contest schedule",
        "url": "https://codeforces.com/contests",
        "expected_outcome": (
            "A timed contest attempt with a rating and a per-problem record of what you could "
            "and could not finish."
        ),
        "gap": "problem_solving",
        "gap_reason": (
            "Timed contests are the evidence a practice gap actually needs; the schedule page is "
            "the publisher's own, so the deadline is never invented."
        ),
        "language": "English",
        "difficulty": "intermediate",
        "duration_minutes": 120,
        "duration_note": "A typical division round is 2 hours.",
        "mode": "online",
        "location": None,
    },
    {
        "id": "attention-is-all-you-need",
        "action_type": "research_paper",
        "title": "Attention Is All You Need",
        "publisher": "arXiv (Vaswani et al., 2017)",
        "source_title": "arXiv:1706.03762 — original paper page",
        "url": "https://arxiv.org/abs/1706.03762",
        "expected_outcome": (
            "A written summary of the transformer architecture and one paragraph you can defend "
            "about why self-attention replaced recurrence."
        ),
        "gap": "technical_depth",
        "gap_reason": (
            "A depth gap in modern ML is addressed by the primary source, not a summary of it, "
            "and the summary you write becomes reviewable evidence."
        ),
        "language": "English",
        "difficulty": "advanced",
        "duration_minutes": 90,
        "duration_note": "Estimated for a first careful read plus notes.",
        "mode": "online",
        "location": None,
    },
    {
        "id": "peer-mock-interview",
        "action_type": "assessment",
        "title": "Peer mock interviews",
        "publisher": "Pramp",
        "source_title": "Pramp — free peer mock interviews",
        "url": "https://www.pramp.com/",
        "expected_outcome": (
            "One completed mock interview with your partner's written feedback on communication "
            "and problem framing."
        ),
        "gap": "communication",
        "gap_reason": (
            "A communication gap is closed by rehearsing under a listener, and a mock interview "
            "is the rehearsal the target role actually uses."
        ),
        "language": "English",
        "difficulty": "intermediate",
        "duration_minutes": 60,
        "duration_note": "The site states that new sessions are hosted on Aced Practice since July 2024.",
        "mode": "online",
        "location": None,
    },
    {
        "id": "fastapi-tutorial",
        "action_type": "project",
        "title": "FastAPI tutorial — build an API end to end",
        "publisher": "FastAPI (Sebastián Ramírez)",
        "source_title": "FastAPI — official tutorial",
        "url": "https://fastapi.tiangolo.com/tutorial/",
        "expected_outcome": (
            "A running API with validation, dependencies, and tests, which you can add to your "
            "reviewed profile as a project."
        ),
        "gap": "experience_evidence",
        "gap_reason": (
            "An experience-evidence gap is addressed by finishing a small project you can "
            "describe, not by reading about one."
        ),
        "language": "English",
        "difficulty": "intermediate",
        "duration_minutes": 480,
        "duration_note": "Estimated to work through the tutorial and keep the result running.",
        "mode": "online",
        "location": None,
    },
    {
        "id": "toastmasters-club-meeting",
        "action_type": "event",
        "title": "Attend a Toastmasters club meeting",
        "publisher": "Toastmasters International",
        "source_title": "Toastmasters International — official find-a-club directory",
        "url": "https://www.toastmasters.org/find-a-club",
        "expected_outcome": (
            "One attended speaking session, in person, with a short note on what you practised."
        ),
        "gap": "communication",
        "gap_reason": (
            "A communication gap needs a live audience; the publisher's own club directory gives "
            "you the venue without inventing one."
        ),
        "language": "English",
        "difficulty": "beginner",
        "duration_minutes": 90,
        "duration_note": "A typical club meeting runs 60–90 minutes; clubs are found through the directory.",
        "mode": "in-person",
        "location": None,
    },
]

CATALOG: list[DevelopmentAction] = [DevelopmentAction(**fixture) for fixture in _FIXTURES]
_BY_ID: dict[str, DevelopmentAction] = {action.id: action for action in CATALOG}

DIFFICULTIES: tuple[str, ...] = ("beginner", "intermediate", "advanced")
MODES: tuple[str, ...] = ("online", "in-person")


def type_spec(action_type: str) -> dict:
    """Registry entry for a type, or the honest fallback for a type nobody declared."""
    declared = ACTION_TYPE_REGISTRY.get(action_type)
    if declared is not None:
        return declared
    return {
        "label": f"{action_type.replace('_', ' ').strip().title()} (custom action type)",
        "states": DEFAULT_ENGAGEMENT_STATES,
        "done_state": DEFAULT_DONE_STATE,
    }


def state_label(state: str) -> str:
    """Readable label for an engagement state, derived when it is not declared."""
    declared = ENGAGEMENT_LABELS.get(state)
    if declared is not None:
        return declared
    return f"{state.replace('_', ' ').strip().title()} (custom state)"


def allowed_states(action_type: str) -> tuple[str, ...]:
    return tuple(type_spec(action_type)["states"])


def find_action(action_id: str) -> DevelopmentAction | None:
    return _BY_ID.get(action_id)


def check_state(action_type: str, state: str) -> str:
    """Fail loud on a state the action's type does not offer."""
    if state not in allowed_states(action_type):
        raise ValueError(
            f"state {state!r} is not offered by action type {action_type!r}; "
            f"allowed: {', '.join(allowed_states(action_type))}"
        )
    return state


def _engagement_view(record: dict | None, action: DevelopmentAction) -> dict | None:
    if record is None:
        return None
    done_state = type_spec(action.action_type)["done_state"]
    return {
        "action_id": record["action_id"],
        "action_type": record["action_type"],
        "state": record["state"],
        "state_label": state_label(record["state"]),
        "done": record["state"] == done_state,
        "note": record["note"],
        "created_at": record["created_at"],
        "updated_at": record["updated_at"],
    }


def action_view(action: DevelopmentAction, record: dict | None) -> dict:
    """One catalog item as the UI receives it: contract fields plus facet labels."""
    spec = type_spec(action.action_type)
    return {
        **action.model_dump(),
        "action_type_label": spec["label"],
        "done_state": spec["done_state"],
        "engagement_states": [
            {"value": state, "label": state_label(state)} for state in allowed_states(action.action_type)
        ],
        "location_note": (
            "Distance unknown — this event is in person and has no recorded venue."
            if action.mode == "in-person" and not action.location
            else None
        ),
        "engagement": _engagement_view(record, action),
    }


def _matches(action: DevelopmentAction, filters: dict) -> bool:
    if filters.get("action_type") and action.action_type != filters["action_type"]:
        return False
    if filters.get("difficulty") and action.difficulty != filters["difficulty"]:
        return False
    if filters.get("language") and action.language.lower() != filters["language"].lower():
        return False
    if filters.get("mode") and action.mode != filters["mode"]:
        return False
    if filters.get("max_duration_minutes") and action.duration_minutes > filters["max_duration_minutes"]:
        return False
    return True


def build_action_catalog(repo: Repository, user_id: int, filters: dict, mock: bool) -> dict:
    """Read the reviewed catalog joined with the user's own engagement records.

    A pure read of the fixture catalog plus persisted user-scoped engagement rows:
    it never calls a provider, so mock and live mode return the same catalog and
    the response only carries the honest mock flag.
    """
    records = {record["action_id"]: record for record in repo.list_action_engagements(user_id)}
    items = [action_view(action, records.get(action.id)) for action in CATALOG]
    filtered = [action_view(action, records.get(action.id)) for action in CATALOG if _matches(action, filters)]

    languages = sorted({action.language for action in CATALOG})
    type_facets = []
    for action_type in sorted({action.action_type for action in CATALOG}):
        spec = type_spec(action_type)
        type_facets.append(
            {
                "value": action_type,
                "label": spec["label"],
                "engagements": [
                    {"value": state, "label": state_label(state)} for state in allowed_states(action_type)
                ],
            }
        )

    engaged = [item for item in items if item["engagement"] is not None]
    by_state: dict[str, int] = {}
    for item in engaged:
        state = item["engagement"]["state"]  # type: ignore[index]
        by_state[state] = by_state.get(state, 0) + 1

    return {
        "actions": filtered,
        "filters": {
            "action_types": type_facets,
            "difficulties": list(DIFFICULTIES),
            "languages": languages,
            "modes": list(MODES),
            "max_duration_minutes": {
                "min": min(action.duration_minutes for action in CATALOG),
                "max": max(action.duration_minutes for action in CATALOG),
            },
        },
        "applied_filters": {
            "action_type": filters.get("action_type"),
            "difficulty": filters.get("difficulty"),
            "language": filters.get("language"),
            "mode": filters.get("mode"),
            "max_duration_minutes": filters.get("max_duration_minutes"),
        },
        "engagement_states": [
            {"value": state, "label": label} for state, label in ENGAGEMENT_LABELS.items()
        ],
        "summary": {
            "catalog_total": len(items),
            "filtered_total": len(filtered),
            "engaged_total": len(engaged),
            "engaged_by_state": by_state,
            "note": PROGRESS_NOTE,
        },
        "discovery": DISCOVERY_STATUS,
        "mock": mock,
    }


def build_engaged_actions(repo: Repository, user_id: int) -> list[dict]:
    """The user's own saved/attending/participating records, newest first."""
    records = repo.list_action_engagements(user_id)
    payload: list[dict] = []
    for record in records:
        action = find_action(record["action_id"])
        if action is None:
            # A record for an action id the catalog no longer holds is reported
            # honestly instead of being silently dropped or re-invented.
            payload.append(
                {
                    "action_id": record["action_id"],
                    "action_type": record["action_type"],
                    "state": record["state"],
                    "state_label": state_label(record["state"]),
                    "done": False,
                    "note": record["note"],
                    "created_at": record["created_at"],
                    "updated_at": record["updated_at"],
                    "action": None,
                    "unavailable_reason": "This action is no longer in the reviewed catalog.",
                }
            )
            continue
        payload.append(
            {
                **(_engagement_view(record, action) or {}),
                "action": action_view(action, record),
                "unavailable_reason": None,
            }
        )
    return payload
