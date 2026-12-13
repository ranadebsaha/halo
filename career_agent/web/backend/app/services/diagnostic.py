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

This module never contacts a provider itself. The question bank serves mock
mode; in live mode the model writes a session's questions from the reviewed
profile and they are stored on the session (see build_model_questions and
session_questions). Completion differs by mode: mock mode scores with the
deterministic rubric engine below, while live mode sends the recorded
answers and reviewed profile to the model
(services/inference.generate_diagnostic_assessment) and this module then
validates that output — rubric keys, quoted evidence, known career
families — before anything is stored (build_model_result).
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone

QUESTION_SET_VERSION = 1
RUBRIC_VERSION = 1
MIN_QUESTIONS = 5
MAX_QUESTIONS = 10
DETAIL_MIN_CHARS = 120  # evidence snippet display cap only, never a scoring threshold
EVIDENCED_MIN_WORDS = 5  # a full thought, however short the sentence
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


def _dimension_key(raw: str, rubric: dict) -> str | None:
    """Map a model-supplied dimension (key, label, or a near variant) onto a
    rubric key; None when it matches nothing the rubric knows."""
    normalized = raw.strip().lower().replace(" ", "_").replace("-", "_")
    candidates = {normalized, normalized + "s", normalized.rstrip("s")}
    for dimension in rubric["dimensions"]:
        key = dimension["key"]
        label = dimension["label"].strip().lower().replace(" ", "_").replace("-", "_")
        if normalized == key or normalized == label or key in candidates or label in candidates:
            return key
    return None


def build_model_questions(payload, rubric: dict) -> list[dict]:
    """Validate model-written questions against the session rubric and assign
    server-owned ids and order. A model dimension given as a label or near
    variant is mapped onto its rubric key. When a dimension is still missing
    while another is repeated, the repeated question is reassigned to the
    missing dimension — the question text is the model's either way, and the
    completion assessment scores dimensions from the answers, so a relabel
    cannot invent evidence."""
    questions: list[dict] = []
    covered: set[str] = set()
    for index, item in enumerate(payload.questions, start=1):
        key = _dimension_key(item.dimension, rubric)
        if key is None:
            raise ValueError(f"Model wrote a question for unknown dimension {item.dimension!r}.")
        covered.add(key)
        questions.append(
            {
                "question_id": f"q_m_{index}",
                "ord": index,
                "prompt": item.prompt,
                "answer_mode": item.answer_mode,
                "dimension": key,
                "condition": None,
            }
        )
    missing = [d["key"] for d in rubric["dimensions"] if d["key"] not in covered]
    if missing:
        counts: dict[str, int] = {}
        for question in questions:
            counts[question["dimension"]] = counts.get(question["dimension"], 0) + 1
        for key in missing:
            duplicate = next((q for q in questions if counts[q["dimension"]] > 1), None)
            if duplicate is None:
                raise ValueError(f"Model questions do not cover dimensions: {missing}.")
            counts[duplicate["dimension"]] -= 1
            duplicate["dimension"] = key
            counts[key] = 1
    return questions


def session_questions(session: dict, bank: list[dict]) -> list[dict]:
    """The questions a session actually runs: the model-written set stored on
    the session in live mode, otherwise the seeded bank."""
    stored = session.get("questions_json")
    if stored:
        return json.loads(stored)
    return bank


def _level_for(answers_for_dimension: list[str], rule: str) -> tuple[str, list[str]]:
    """Whatever the candidate actually wrote counts: a full thought (five or
    more words) is evidenced, a shorter fragment is partially evidenced, and
    only a dimension with no recorded answer at all is not evidenced. There
    is deliberately no character-count threshold."""
    recorded = [answer for answer in answers_for_dimension if answer.strip()]
    if not recorded:
        return "not_evidenced", []
    if any(len(answer.split()) >= EVIDENCED_MIN_WORDS for answer in recorded):
        return "evidenced", recorded
    return "partially_evidenced", recorded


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
        if not recorded:
            # Sessions whose questions were written by the model carry their
            # dimension on each question instead of in the rubric's id list.
            recorded = [
                (q["question_id"], answers[q["question_id"]])
                for q in bank
                if q.get("dimension") == dimension["key"] and q["question_id"] in answers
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


def _evidence_is_grounded(item: str, answers: dict[str, str]) -> bool:
    """A model evidence line is accepted only when it quotes the candidate's
    own words: an exact quoted span, a verbatim substring, or a run of at
    least three consecutive words from a recorded answer."""
    lowered = item.lower()
    for answer in answers.values():
        text = " ".join(answer.lower().split())
        if not text:
            continue
        if text in lowered or lowered in text:
            return True
        words = text.split()
        for start in range(0, max(0, len(words) - 2)):
            if " ".join(words[start : start + 3]) in lowered:
                return True
    return False


def build_model_result(
    *,
    payload,
    mode: str,
    target_role: str | None,
    rubric: dict,
    answers: dict[str, str],
    market_context: dict | None,
    questions: list[dict] | None = None,
) -> dict:
    """Assemble the stored result from live model output, keeping every claim
    the server can check under server control: dimension keys and rules come
    from the session's rubric, evidence must quote recorded answers, ranked
    families must come from the known catalog, and ranks/ids are assigned
    server-side. Two facts the server knows better than the model are also
    enforced: a dimension with a recorded answer is never "not evidenced"
    (whatever the candidate wrote counts, with a fragment counting as
    partially evidenced), and grounded evidence is filled from the recorded
    answer itself when the model quoted nothing usable. Invalid model
    output raises ValueError (the router maps it to a clear 502 and the
    session stays in progress for a retry)."""
    rubric_dimensions = {d["key"]: d for d in rubric["dimensions"]}
    returned = {d.key: d for d in payload.dimensions}
    if set(returned) != set(rubric_dimensions):
        raise ValueError(
            f"Model returned dimensions {sorted(returned)}; the rubric requires {sorted(rubric_dimensions)}."
        )
    # Which dimensions actually received an answer, from the session's own
    # questions (each carries its dimension) or the rubric's question ids.
    answered_dimensions: dict[str, list[str]] = {}
    for question in questions or []:
        answer = answers.get(question["question_id"])
        if answer and answer.strip():
            answered_dimensions.setdefault(question["dimension"], []).append(answer)
    for rubric_dimension in rubric["dimensions"]:
        for qid in rubric_dimension.get("question_ids", []):
            answer = answers.get(qid)
            if answer and answer.strip():
                answered_dimensions.setdefault(rubric_dimension["key"], []).append(answer)

    dimensions: list[dict] = []
    for key, rubric_dimension in rubric_dimensions.items():
        assessed = returned[key]
        evidence = [item for item in assessed.evidence if _evidence_is_grounded(item, answers)]
        level = assessed.level
        recorded = answered_dimensions.get(key, [])
        if recorded:
            floor_level, _ = _level_for(recorded, rubric_dimension["rule"])
            if level == "not_evidenced":
                level = floor_level
            if not evidence:
                snippet = " ".join(recorded[0].split())[:DETAIL_MIN_CHARS]
                evidence = [f"Recorded answer: \"{snippet}\""]
        elif level != "not_evidenced":
            # The model claimed evidence where no answer exists: keep the
            # claim only if it quoted something real, else fail loud.
            if not evidence:
                raise ValueError(f"Model marked dimension {key!r} as {level} without quoting any recorded answer.")
        dimensions.append(
            {
                "key": key,
                "label": rubric_dimension["label"],
                "level": level,
                "rule": rubric_dimension["rule"],
                "evidence": evidence,
            }
        )

    career_paths = None
    if mode == "career_discovery":
        catalog = {path["family"]: path for path in CAREER_PATHS}
        ranked: list[dict] = []
        seen: set[str] = set()
        for suggestion in payload.career_paths:
            entry = catalog.get(suggestion.family)
            if entry is None:
                raise ValueError(f"Model suggested {suggestion.family!r}, which is not a known career family.")
            if suggestion.family in seen:
                continue
            seen.add(suggestion.family)
            ranked.append(
                {
                    "rank": len(ranked) + 1,
                    "id": entry["id"],
                    "family": suggestion.family,
                    "why": suggestion.why,
                    "evidence_gaps": suggestion.evidence_gaps,
                }
            )
        if not ranked:
            raise ValueError("Model returned no career paths for a career_discovery session.")
        career_paths = ranked[:MAX_RANKED_PATHS]

    return {
        "mode": mode,
        "target_role": target_role,
        "question_set_version": QUESTION_SET_VERSION,
        "rubric_version": RUBRIC_VERSION,
        "questions_answered": len(answers),
        "dimensions": dimensions,
        "career_paths": career_paths,
        "market": market_note(market_context),
        "disclaimer": RESULT_DISCLAIMER,
        "mock": False,
    }
