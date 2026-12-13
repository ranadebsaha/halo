"""Task 17 adaptive diagnostic API (authenticated, user-scoped).

Two modes: `career_discovery` (user wants help choosing a goal) and
`goal_diagnostic` (user already has a target role). Both require a reviewed
profile (409 otherwise). The question flow is bounded (5-10 questions) and
answer-dependent; completion requires an explicit integrity affirmation (the
candidate's own statement — never an AI-authorship detection claim) and returns
transparent dimension-level feedback computed only from recorded evidence.
Career-discovery results rank a small set of career paths/job-role families;
a suggested path becomes the active goal only after explicit confirmation.

Mock mode is deterministic and honestly labelled (mock=true): questions come
from the seeded versioned bank and completion scores from the versioned
rubric. In live mode the model writes the session's questions from the
reviewed profile at start (stored on the session) and, on completion,
assesses the recorded answers and ranks the career paths; the server
validates both outputs (rubric dimension keys, evidence quoting the
candidate's own answers, known career families) before storing anything.
A provider or validation failure is a 502 and leaves the session in
progress (or uncreated, at start) for a retry. A suggested path becomes
the active goal only after explicit confirmation.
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
from ..services.inference import generate_diagnostic_assessment, generate_diagnostic_questions
from ..services.structured import ModelOutputError

router = APIRouter(prefix="/diagnostic", tags=["diagnostic"])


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
    questions = diag.session_questions(session, bank)
    answers = repo.get_diagnostic_answers(session_id)
    selected = diag.select_questions(questions, {qid: a["answer"] for qid, a in answers.items()})
    detail = _public_session(session, mock=config.mock_mode())
    detail["questions"] = [diag.public_question(q, session["target_role"]) for q in selected]
    detail["answers"] = {qid: a["answer"] for qid, a in answers.items()}
    detail["answered_count"] = len(answers)
    upcoming = diag.next_question(questions, {qid: a["answer"] for qid, a in answers.items()}) if session["status"] == "in_progress" else None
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
    _require_reviewed_profile(repo, user["id"])
    if body.mode == DiagnosticMode.GOAL_DIAGNOSTIC:
        saved_roles = {t["value"] for t in repo.list_targets(user["id"]) if t["kind"] == "role"}
        profile_goal = repo.get_reviewed_profile(user["id"])["goal"]
        if body.target_role not in saved_roles and body.target_role != profile_goal:
            raise HTTPException(status_code=422, detail="target_role must be one of your saved target roles or reviewed profile goal.")
    questions = None
    if not config.mock_mode():
        # Live mode: the model writes this session's questions from the
        # reviewed profile. Generation happens before the session exists, so
        # a provider/validation failure (502) creates no half-started session.
        # One corrected retry is allowed when the first set misses a rubric
        # dimension; after that the failure is loud, never a silent bank swap.
        _, rubric = _bank_and_rubric(repo, body.mode.value)
        profile = repo.get_reviewed_profile(user["id"])
        correction: str | None = None
        last_error: ValueError | None = None
        for _attempt in range(2):
            payload = generate_diagnostic_questions(
                mode=body.mode.value,
                target_role=body.target_role,
                profile=profile,
                rubric_dimensions=rubric["dimensions"],
                correction=correction,
            )
            try:
                questions = diag.build_model_questions(payload, rubric)
                break
            except ValueError as error:
                last_error = error
                correction = (
                    f"A previous attempt failed validation: {error} "
                    "Return questions that between them cover every listed dimension key at least once, "
                    "using the dimension keys exactly as written."
                )
        if questions is None:
            raise ModelOutputError(f"Diagnostic questions failed validation: {last_error}") from last_error
    session = repo.create_diagnostic_session(
        user["id"],
        mode=body.mode.value,
        target_role=body.target_role,
        question_set_version=diag.QUESTION_SET_VERSION,
        rubric_version=diag.RUBRIC_VERSION,
        market_context=body.market_context.model_dump() if body.market_context else None,
        questions=questions,
    )
    return _session_detail(repo, user["id"], session["id"])


@router.get("/sessions")
def list_sessions(user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    return [_public_session(s, mock=config.mock_mode()) for s in repo.list_diagnostic_sessions(user["id"])]


@router.get("/sessions/{session_id}")
def get_session(session_id: int, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    return _session_detail(repo, user["id"], session_id)


@router.post("/sessions/{session_id}/answers")
def submit_answer(
    session_id: int,
    body: DiagnosticAnswerSubmit,
    user: dict = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
):
    session = _get_session(repo, user["id"], session_id)
    if session["status"] != "in_progress":
        raise HTTPException(status_code=409, detail="This diagnostic session is already completed.")
    bank, _ = _bank_and_rubric(repo, session["mode"])
    questions = diag.session_questions(session, bank)
    answers = repo.get_diagnostic_answers(session_id)
    selected_ids = {q["question_id"] for q in diag.select_questions(questions, {qid: a["answer"] for qid, a in answers.items()})}
    if body.question_id not in selected_ids:
        raise HTTPException(status_code=422, detail="question_id is not part of this session's selected question set.")
    question = next(q for q in questions if q["question_id"] == body.question_id)
    repo.upsert_diagnostic_answer(session_id, body.question_id, body.answer, question["answer_mode"])
    return _session_detail(repo, user["id"], session_id)


@router.post("/sessions/{session_id}/complete")
def complete_session(
    session_id: int,
    body: DiagnosticCompleteRequest,
    user: dict = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
):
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
    profile = repo.get_reviewed_profile(user["id"])
    if config.mock_mode():
        result = diag.compute_result(
            mode=session["mode"],
            target_role=session["target_role"],
            bank=bank,
            rubric=rubric,
            answers=answer_map,
            profile=profile,
            market_context=market_context,
            mock=True,
        )
    else:
        # Live mode: the model assesses the answers and ranks the paths. The
        # provider call happens before any state change, so a provider or
        # validation failure (502) leaves the session in progress for a retry.
        selected = diag.select_questions(diag.session_questions(session, bank), answer_map)
        payload = generate_diagnostic_assessment(
            mode=session["mode"],
            target_role=session["target_role"],
            profile=profile,
            questions=[diag.public_question(q, session["target_role"]) for q in selected],
            answers=answer_map,
            rubric_dimensions=rubric["dimensions"],
            career_families=[path["family"] for path in diag.CAREER_PATHS],
        )
        try:
            result = diag.build_model_result(
                payload=payload,
                mode=session["mode"],
                target_role=session["target_role"],
                rubric=rubric,
                answers=answer_map,
                market_context=market_context,
                questions=selected,
            )
        except ValueError as error:
            raise ModelOutputError(f"Diagnostic assessment failed validation: {error}") from error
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
    if not repo.delete_scoped("diagnostic_sessions", user["id"], session_id):
        raise HTTPException(status_code=404, detail="Diagnostic session not found for this user.")
