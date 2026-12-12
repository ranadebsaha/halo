"""Task 17 adaptive diagnostic engine — deterministic and evidence-only.

The question bank and rubrics are versioned records seeded by migration v11.
Question selection is bounded (5-10 questions) and answer-dependent: core
questions always run, conditional questions join only when a recorded answer
matches their trigger keywords, and the set never exceeds MAX_QUESTIONS.

Feedback is computed only from recorded evidence (the session's own answers
plus the reviewed profile). It makes no aptitude, hiring-probability,
job-guarantee, or identity-verification claim. Current-market claims appear
only when the candidate supplied fresh, verified context at session start, and
are always shown with their source and stated freshness.

This module never contacts a provider: live generation for this schema stays
gated (the router returns 502 in real mode) until the private endpoint passes
manual validation for this schema.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone

QUESTION_SET_VERSION = 1
RUBRIC_VERSION = 1
MIN_QUESTIONS = 5
MAX_QUESTIONS = 10
DETAIL_MIN_CHARS = 120
MAX_RANKED_PATHS = 5

RESULT_DISCLAIMER = (
    "Dimension feedback reflects only your recorded answers and reviewed profile "
    "evidence. It is not an aptitude test, a hiring probability, a job guarantee, "
    "or an identity verification."
)

MARKET_UNAVAILABLE = (
    "Current market data is unavailable: no fresh, verified source was supplied "
    "with this session."
)

# Small fixed catalog of career paths / job-role families ranked in
# career_discovery. Ranking uses only recorded profile + answer evidence.
CAREER_PATHS: list[dict] = [
    {
        "id": "software-engineering",
        "family": "Software Engineering",
        "keywords": ["software", "code", "coding", "program", "build", "app", "debug", "developer", "engineer", "python", "java", "javascript", "typescript", "sql", "api", "system", "git", "web", "script"],
    },
    {
        "id": "data-analytics",
        "family": "Data & Analytics",
        "keywords": ["data", "analytics", "analysis", "sql", "excel", "dashboard", "statistics", "visualization", "machine learning", "pandas", "report", "insights"],
    },
    {
        "id": "product-management",
        "family": "Product Management",
        "keywords": ["product", "roadmap", "prioritize", "stakeholder", "requirements", "user research", "launch", "feature", "coordinate"],
    },
    {
        "id": "design-ux",
        "family": "Design (UX/UI)",
        "keywords": ["design", "ux", "ui", "figma", "wireframe", "prototype", "visual", "interface", "typography"],
    },
    {
        "id": "cybersecurity",
        "family": "Cybersecurity",
        "keywords": ["security", "network", "vulnerability", "encryption", "hacking", "secure", "firewall", "malware"],
    },
    {
        "id": "quality-testing",
        "family": "Quality Assurance & Testing",
        "keywords": ["test", "testing", "qa", "quality", "automation", "bug", "regression"],
    },
    {
        "id": "technical-sales",
        "family": "Technical Sales & Solutions",
        "keywords": ["sales", "client", "customer", "present", "communicate", "explain", "demo", "proposal", "pitch", "technical"],
    },
]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_question_bank(conn: sqlite3.Connection, mode: str, version: int = QUESTION_SET_VERSION) -> list[dict]:
    rows = conn.execute(
        "SELECT question_id, ord, prompt, answer_mode, dimension, condition_json FROM diagnostic_question_bank "
        "WHERE version = ? AND mode = ? ORDER BY ord",
        (version, mode),
    ).fetchall()
    bank: list[dict] = []
    for row in rows:
        record = dict(row)
        record["condition"] = json.loads(record.pop("condition_json")) if record["condition_json"] else None
        bank.append(record)
    return bank


def load_rubric(conn: sqlite3.Connection, mode: str, version: int = RUBRIC_VERSION) -> dict:
    row = conn.execute(
        "SELECT dimensions_json FROM diagnostic_rubrics WHERE version = ? AND mode = ?",
        (version, mode),
    ).fetchone()
    assert row is not None, f"missing rubric for mode={mode} version={version}"
    return {"version": version, "mode": mode, "dimensions": json.loads(row["dimensions_json"])}


def select_questions(bank: list[dict], answers: dict[str, str]) -> list[dict]:
    """Bounded, answer-dependent selection. Core questions always run;
    conditional questions join when their dependency answer matches a trigger
    keyword; the total is capped at MAX_QUESTIONS and floored at MIN_QUESTIONS
    (the floor fills from the remaining bank in order)."""
    selected: list[dict] = [q for q in bank if q["condition"] is None]
    chosen = {q["question_id"] for q in selected}
    for question in bank:
        if len(selected) >= MAX_QUESTIONS:
            break
        if question["condition"] is None or question["question_id"] in chosen:
            continue
        dependency_answer = answers.get(question["condition"]["depends_on"], "").lower()
        if any(keyword in dependency_answer for keyword in question["condition"]["contains_any"]):
            selected.append(question)
            chosen.add(question["question_id"])
    if len(selected) < MIN_QUESTIONS:
        for question in bank:
            if len(selected) >= MIN_QUESTIONS:
                break
            if question["question_id"] not in chosen:
                selected.append(question)
                chosen.add(question["question_id"])
    selected.sort(key=lambda q: q["ord"])
    return selected


def next_question(bank: list[dict], answers: dict[str, str]) -> dict | None:
    """The first selected question (in bank order) that has no recorded answer."""
    for question in select_questions(bank, answers):
        if question["question_id"] not in answers:
            return question
    return None


def public_question(question: dict, target_role: str | None) -> dict:
    """The client-facing question shape: the adaptive condition stays server-side."""
    prompt = question["prompt"]
    if target_role:
        prompt = prompt.replace("{role}", target_role)
    return {
        "question_id": question["question_id"],
        "ord": question["ord"],
        "prompt": prompt,
        "answer_mode": question["answer_mode"],
        "dimension": question["dimension"],
    }


def _level_for(answers_for_dimension: list[str], rule: str) -> tuple[str, list[str]]:
    if not answers_for_dimension:
        return "not_evidenced", []
    if any(len(answer) >= DETAIL_MIN_CHARS for answer in answers_for_dimension):
        return "evidenced", answers_for_dimension
    return "partially_evidenced", answers_for_dimension


def compute_dimensions(rubric: dict, bank: list[dict], answers: dict[str, str]) -> list[dict]:
    """Transparent dimension-level feedback: each dimension reports its exact
    rule and quotes only recorded answer evidence."""
    prompt_by_id = {q["question_id"]: q["prompt"] for q in bank}
    dimensions: list[dict] = []
    for dimension in rubric["dimensions"]:
        recorded = [
            (qid, answers[qid])
            for qid in dimension["question_ids"]
            if qid in answers
        ]
        level, _ = _level_for([text for _, text in recorded], dimension["rule"])
        evidence: list[str] = []
        for qid, text in recorded[:2]:
            snippet = text.strip().replace("\n", " ")
            if len(snippet) > DETAIL_MIN_CHARS:
                snippet = snippet[:DETAIL_MIN_CHARS] + "…"
            prompt_snippet = prompt_by_id.get(qid, qid)
            if len(prompt_snippet) > 80:
                prompt_snippet = prompt_snippet[:80] + "…"
            evidence.append(f"Recorded answer to \"{prompt_snippet}\": \"{snippet}\"")
        dimensions.append(
            {
                "key": dimension["key"],
                "label": dimension["label"],
                "level": level,
                "rule": dimension["rule"],
                "evidence": evidence,
            }
        )
    return dimensions


def _evidence_text(profile: dict, answers: dict[str, str]) -> tuple[str, list[tuple[str, str]]]:
    """All text the ranking may use, with an evidence label per fragment."""
    fragments: list[tuple[str, str]] = []
    for skill in profile.get("skills") or []:
        value = skill.get("value", "")
        if value:
            fragments.append((f"reviewed profile skill \"{value}\"", value))
    for field, label in (("goal", "reviewed profile goal"), ("work_mode", "reviewed profile work mode"), ("headline", "reviewed profile headline")):
        value = profile.get(field)
        if value:
            fragments.append((f"{label} \"{value}\"", str(value)))
    for role in profile.get("target_roles") or []:
        fragments.append((f"reviewed profile target role \"{role}\"", role))
    for qid, text in answers.items():
        fragments.append((f"your recorded answer to \"{qid}\"", text))
    combined = " ".join(fragment for _, fragment in fragments).lower()
    return combined, fragments


def rank_career_paths(profile: dict, answers: dict[str, str], dimensions: list[dict]) -> list[dict]:
    """Rank a small set of career paths/job-role families using only profile and
    answer evidence. No market, demand, or hiring-probability claim is made."""
    combined, fragments = _evidence_text(profile, answers)
    scored: list[tuple[int, int, dict, list[str]]] = []
    for catalog_index, path in enumerate(CAREER_PATHS):
        matches = sorted({keyword for keyword in path["keywords"] if keyword in combined})
        if not matches:
            continue
        why: list[str] = []
        for label, fragment in fragments:
            lowered = fragment.lower()
            hit = sorted({keyword for keyword in path["keywords"] if keyword in lowered})
            if hit:
                why.append(f"{label} matches this family on: {', '.join(hit)}.")
            if len(why) >= 6:
                break
        scored.append((-len(matches), catalog_index, path, why))
    scored.sort(key=lambda item: (item[0], item[1]))
    gaps = [
        f"No recorded answer yet fully covers the \"{dimension['label']}\" dimension."
        for dimension in dimensions
        if dimension["level"] != "evidenced"
    ]
    ranked: list[dict] = []
    for rank, (_, _, path, why) in enumerate(scored[:MAX_RANKED_PATHS], start=1):
        ranked.append(
            {
                "rank": rank,
                "id": path["id"],
                "family": path["family"],
                "why": why,
                "evidence_gaps": list(gaps),
            }
        )
    return ranked


def market_note(market_context: dict | None) -> dict:
    """Current-market claims only with fresh, verified supplied context, shown
    with visible source and freshness; otherwise state it is unavailable."""
    if market_context:
        return {
            "available": True,
            "source": market_context["source"],
            "as_of": market_context["as_of"],
            "note": "Market context you supplied with this session, shown with its stated source and freshness; it is not independently verified.",
        }
    return {"available": False, "note": MARKET_UNAVAILABLE}


def compute_result(
    *,
    mode: str,
    target_role: str | None,
    bank: list[dict],
    rubric: dict,
    answers: dict[str, str],
    profile: dict,
    market_context: dict | None,
    mock: bool,
) -> dict:
    dimensions = compute_dimensions(rubric, bank, answers)
    result: dict = {
        "mode": mode,
        "target_role": target_role,
        "question_set_version": QUESTION_SET_VERSION,
        "rubric_version": RUBRIC_VERSION,
        "questions_answered": len(answers),
        "dimensions": dimensions,
        "career_paths": rank_career_paths(profile, answers, dimensions) if mode == "career_discovery" else None,
        "market": market_note(market_context),
        "disclaimer": RESULT_DISCLAIMER,
        "mock": mock,
    }
    return result
