"""Task 17 adaptive diagnostic API (authenticated, user-scoped).

Two modes: `career_discovery` (user wants help choosing a goal) and
`goal_diagnostic` (user already has a target role). Both require a reviewed
profile (409 otherwise). The question flow is bounded (5-10 questions) and
answer-dependent; completion requires an explicit integrity affirmation (the
candidate's own statement — never an AI-authorship detection claim) and returns
transparent dimension-level feedback computed only from recorded evidence.
Career-discovery results rank a small set of career paths/job-role families;
a suggested path becomes the active goal only after explicit confirmation.

Mock mode is deterministic and honestly labelled (mock=true). Live generation
for this schema stays gated: in real mode every route returns a clear 502 and
never contacts a provider until the private endpoint passes manual validation
for this schema.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException

from .. import config
from ..db.repository import Repository
from ..dependencies import get_current_user, get_repository
from ..diagnostic_schemas import (
    DiagnosticAnswerSubmit,
    DiagnosticCompleteRequest,
    DiagnosticConfirmGoal,
    DiagnosticMode,
    DiagnosticStartRequest,
)
from ..services import diagnostic as diag

router = APIRouter(prefix="/diagnostic", tags=["diagnostic"])

LIVE_GATED_MESSAGE = (
    "Live generation for the adaptive diagnostic schema is gated until the private "
    "endpoint passes manual validation for this schema. Mock mode provides the "
    "deterministic local experience."
)


def _gate_live() -> None:
    """Fail loud: real mode never calls a provider for this schema yet."""
    if not config.mock_mode():
        raise HTTPException(status_code=502, detail=LIVE_GATED_MESSAGE)


def _require_reviewed_profile(repo: Repository, user_id: int) -> None:
    if repo.get_reviewed_profile(user_id)["reviewed_at"] is None:
        raise HTTPException(
            status_code=409,
            detail="Review and submit your profile before starting a diagnostic.",
        )


def _get_session(repo: Repository, user_id: int, session_id: int) -> dict:
    session = repo.get_diagnostic_session(user_id, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Diagnostic session not found for this user.")
    return session


def _bank_and_rubric(repo: Repository, mode: str) -> tuple[list[dict], dict]:
    bank = diag.load_question_bank(repo.conn, mode)
    rubric = diag.load_rubric(repo.conn, mode)
    return bank, rubric


def _public_session(session: dict, mock: bool) -> dict:
    return {
        "id": session["id"],
        "mode": session["mode"],
        "target_role": session["target_role"],
        "question_set_version": session["question_set_version"],
        "rubric_version": session["rubric_version"],
        "status": session["status"],
        "integrity_affirmed": bool(session["integrity_affirmed"]),
        "confirmed_goal": session["confirmed_goal"],
        "started_at": session["started_at"],
        "completed_at": session["completed_at"],
        "mock": mock,
    }


def _session_detail(repo: Repository, user_id: int, session_id: int) -> dict:
    session = _get_session(repo, user_id, session_id)
    bank, _ = _bank_and_rubric(repo, session["mode"])
    answers = repo.get_diagnostic_answers(session_id)
    selected = diag.select_questions(bank, {qid: a["answer"] for qid, a in answers.items()})
    detail = _public_session(session, mock=True)
    detail["questions"] = [diag.public_question(q, session["target_role"]) for q in selected]
    detail["answers"] = {qid: a["answer"] for qid, a in answers.items()}
    detail["answered_count"] = len(answers)
    upcoming = diag.next_question(bank, {qid: a["answer"] for qid, a in answers.items()}) if session["status"] == "in_progress" else None
    detail["next_question"] = diag.public_question(upcoming, session["target_role"]) if upcoming else None
    detail["can_complete"] = session["status"] == "in_progress" and len(answers) >= diag.MIN_QUESTIONS
    detail["result"] = json.loads(session["result_json"]) if session["result_json"] else None
    return detail


@router.post("/sessions", status_code=201)
def start_session(
    body: DiagnosticStartRequest,
    user: dict = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
):
    _gate_live()
    _require_reviewed_profile(repo, user["id"])
    if body.mode == DiagnosticMode.GOAL_DIAGNOSTIC:
        saved_roles = {t["value"] for t in repo.list_targets(user["id"]) if t["kind"] == "role"}
        profile_goal = repo.get_reviewed_profile(user["id"])["goal"]
        if body.target_role not in saved_roles and body.target_role != profile_goal:
            raise HTTPException(status_code=422, detail="target_role must be one of your saved target roles or reviewed profile goal.")
    session = repo.create_diagnostic_session(
        user["id"],
        mode=body.mode.value,
        target_role=body.target_role,
        question_set_version=diag.QUESTION_SET_VERSION,
        rubric_version=diag.RUBRIC_VERSION,
        market_context=body.market_context.model_dump() if body.market_context else None,
    )
    return _session_detail(repo, user["id"], session["id"])


@router.get("/sessions")
def list_sessions(user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    _gate_live()
    return [_public_session(s, mock=True) for s in repo.list_diagnostic_sessions(user["id"])]


@router.get("/sessions/{session_id}")
def get_session(session_id: int, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    _gate_live()
    return _session_detail(repo, user["id"], session_id)


@router.post("/sessions/{session_id}/answers")
def submit_answer(
    session_id: int,
    body: DiagnosticAnswerSubmit,
    user: dict = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
):
    _gate_live()
    session = _get_session(repo, user["id"], session_id)
    if session["status"] != "in_progress":
        raise HTTPException(status_code=409, detail="This diagnostic session is already completed.")
    bank, _ = _bank_and_rubric(repo, session["mode"])
    answers = repo.get_diagnostic_answers(session_id)
    selected_ids = {q["question_id"] for q in diag.select_questions(bank, {qid: a["answer"] for qid, a in answers.items()})}
    if body.question_id not in selected_ids:
        raise HTTPException(status_code=422, detail="question_id is not part of this session's selected question set.")
    question = next(q for q in bank if q["question_id"] == body.question_id)
    repo.upsert_diagnostic_answer(session_id, body.question_id, body.answer, question["answer_mode"])
    return _session_detail(repo, user["id"], session_id)


@router.post("/sessions/{session_id}/complete")
def complete_session(
    session_id: int,
    body: DiagnosticCompleteRequest,
    user: dict = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
):
    _gate_live()
    session = _get_session(repo, user["id"], session_id)
    if session["status"] != "in_progress":
        raise HTTPException(status_code=409, detail="This diagnostic session is already completed.")
    bank, rubric = _bank_and_rubric(repo, session["mode"])
    answers = repo.get_diagnostic_answers(session_id)
    answer_map = {qid: a["answer"] for qid, a in answers.items()}
    if len(answer_map) < diag.MIN_QUESTIONS:
        raise HTTPException(
            status_code=409,
            detail=f"Answer at least {diag.MIN_QUESTIONS} questions before completing (currently {len(answer_map)}).",
        )
    market_context = json.loads(session["market_context_json"]) if session["market_context_json"] else None
    result = diag.compute_result(
        mode=session["mode"],
        target_role=session["target_role"],
        bank=bank,
        rubric=rubric,
        answers=answer_map,
        profile=repo.get_reviewed_profile(user["id"]),
        market_context=market_context,
        mock=True,
    )
    completed = repo.complete_diagnostic_session(
        user["id"],
        session_id,
        result=result,
        integrity_affirmed_at=datetime.now(timezone.utc).isoformat(),
    )
    assert completed is not None
    return _session_detail(repo, user["id"], session_id)


@router.post("/sessions/{session_id}/confirm-goal")
def confirm_goal(
    session_id: int,
    body: DiagnosticConfirmGoal,
    user: dict = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
):
    _gate_live()
    session = _get_session(repo, user["id"], session_id)
    if session["status"] != "completed" or session["mode"] != "career_discovery":
        raise HTTPException(status_code=409, detail="Only a completed career_discovery session can confirm a goal.")
    if session["confirmed_goal"]:
        raise HTTPException(status_code=409, detail="This session already has a confirmed goal.")
    ranked = {path["family"] for path in json.loads(session["result_json"])["career_paths"]}
    if body.path not in ranked:
        raise HTTPException(status_code=422, detail="path must be one of this session's ranked career paths.")
    updated = repo.confirm_diagnostic_goal(user["id"], session_id, body.path)
    assert updated is not None
    return _session_detail(repo, user["id"], session_id)


@router.delete("/sessions/{session_id}", status_code=204)
def delete_session(session_id: int, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    _gate_live()
    if not repo.delete_scoped("diagnostic_sessions", user["id"], session_id):
        raise HTTPException(status_code=404, detail="Diagnostic session not found for this user.")
