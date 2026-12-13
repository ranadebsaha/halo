"""Jobs-for-you: open opportunities the user saved, ordered by how their own
recorded profile matches them.

Nothing is fetched, scraped, or invented: the only jobs shown are the
opportunities already stored in the user's workspace (added from Activity or
saved from a posting). Ordering is a transparent text overlap between each
opportunity's own title/organization/note and the user's recorded interests
(target roles and goal) and skills from the reviewed profile — the matched
words are returned with each job so the user can see exactly why it ranks
there. This is a pure read of persisted data and never calls a provider, so
it behaves identically in mock and live mode.
"""

from __future__ import annotations

import json
import re

from ..db.repository import Repository
from .diagnostic import CAREER_PATHS

_STOPWORDS = {"and", "or", "the", "for", "with", "a", "an", "in", "of", "to"}


def _tokens(text: str) -> set[str]:
    return {t for t in re.split(r"[^a-z0-9+#.]+", text.lower()) if len(t) >= 3 and t not in _STOPWORDS}


def _matched_interest(interest: str, text: str, text_tokens: set[str]) -> bool:
    if interest.lower() in text:
        return True
    tokens = _tokens(interest)
    if not tokens:
        return False
    # "Backend Engineer" matches a posting naming either word pair fully or
    # at least two of its significant words; a one-word interest needs it.
    return len(tokens & text_tokens) >= min(2, len(tokens))


def build_jobs_for_you(repo: Repository, user_id: int, mock: bool) -> dict:
    profile = repo.get_reviewed_profile(user_id)
    targets = repo.list_targets(user_id)
    opportunities = repo.list_opportunities(user_id)

    skills = [s["value"] for s in profile["skills"]]
    target_roles = [t["value"] for t in targets if t["kind"] == "role"] or list(profile["target_roles"])
    target_companies = [t["value"] for t in targets if t["kind"] == "company"] or list(profile["target_companies"])
    goal = (profile["goal"] or "").strip() or None
    interests = list(dict.fromkeys([*target_roles, *([goal] if goal else [])]))
    resume = profile.get("resume")

    jobs: list[dict] = []
    for opp in opportunities:
        if opp["status"] == "closed":
            continue
        text = f"{opp['title']} {opp['organization']} {opp['kind']} {opp['note']}".lower()
        text_tokens = _tokens(text)
        # A skill matches when its name (or all of its words) appears in the
        # opportunity's own text — never because a model guessed it.
        matched_skills = [s for s in skills if s.lower() in text or (_tokens(s) and _tokens(s).issubset(text_tokens))]
        matched_interests = [i for i in interests if _matched_interest(i, text, text_tokens)]
        matched_companies = [c for c in target_companies if c.lower() in text]
        score = 2 * len(matched_interests) + len(matched_skills) + len(matched_companies)
        jobs.append(
            {
                "id": opp["id"],
                "title": opp["title"],
                "organization": opp["organization"],
                "kind": opp["kind"],
                "status": opp["status"],
                "url": opp["url"],
                "date": opp["date"],
                "note": opp["note"],
                "source_title": opp["source_title"],
                "source_url": opp["source_url"],
                "matched_skills": matched_skills,
                "matched_interests": matched_interests,
                "matched_companies": matched_companies,
                "score": score,
            }
        )
    # Stable sort: strongest recorded match first, saved order kept within a tie.
    jobs.sort(key=lambda job: -job["score"])

    # Suggested roles: the ranked career paths from the latest completed
    # career-discovery diagnostic (model-generated in live mode), each with a
    # transparent evidence score — the share of the user's own recorded
    # skills that support that role. It is evidence coverage, never a
    # hiring or selection probability, and no posting is invented.
    suggestions: list[dict] = []
    sessions = repo.list_diagnostic_sessions(user_id)
    completed_discovery = [
        s for s in sessions if s["status"] == "completed" and s["mode"] == "career_discovery" and s.get("result_json")
    ]
    if completed_discovery:
        latest = max(completed_discovery, key=lambda s: s["id"])
        result = json.loads(latest["result_json"])
        catalog = {path["family"]: path for path in CAREER_PATHS}
        for path in result.get("career_paths") or []:
            entry = catalog.get(path["family"])
            keywords = entry["keywords"] if entry else []
            # A skill supports the role when one of the family's recorded
            # keywords appears in the skill's own name.
            matched = [skill for skill in skills if any(keyword in skill.lower() for keyword in keywords)]
            suggestions.append(
                {
                    "rank": path["rank"],
                    "family": path["family"],
                    "why": path.get("why", []),
                    "evidence_gaps": path.get("evidence_gaps", []),
                    "matched_skills": matched,
                    "skills_total": len(skills),
                    "match_percent": round(100 * len(matched) / len(skills)) if skills else 0,
                    "session_id": latest["id"],
                }
            )
        suggestions.sort(key=lambda item: item["rank"])
        # Once a goal is chosen, the Jobs page is about that goal only: other
        # ranked families from the discovery stay on the diagnostic result,
        # they do not compete for attention here. A goal named differently
        # from the family ("Backend Engineer" for Software Engineering) still
        # counts as choosing it when they share a stemmed word.
        def _stem(word: str) -> str:
            return word[:-3] if word.endswith("ing") else word

        chosen_tokens = {
            _stem(token)
            for value in [goal or "", *target_roles]
            for token in re.split(r"[^a-z]+", value.lower())
            if len(token) >= 4
        }
        if chosen_tokens:
            suggestions = [
                item
                for item in suggestions
                if {_stem(token) for token in re.split(r"[^a-z]+", item["family"].lower()) if len(token) >= 4}
                & chosen_tokens
            ]

    return {
        "basis": {
            "profile_reviewed": profile["reviewed_at"] is not None,
            "resume_on_file": resume is not None,
            "resume_file_name": resume["file_name"] if resume else None,
            "experience_level": profile["experience_level"],
            "skills": skills,
            "target_roles": target_roles,
            "target_companies": target_companies,
            "goal": goal,
        },
        "jobs": jobs,
        "suggestions": suggestions,
        "note": (
            "Only opportunities you saved are shown, ordered by overlap with your recorded "
            "skills and target roles. Nothing is fetched from job boards or invented."
        ),
        "mock": mock,
    }
