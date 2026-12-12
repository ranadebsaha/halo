"""Resume routes: the Task 12 diagnostic plus the Task 16 secure ingestion seam.

POST /api/resume/upload is the authenticated, user-scoped multipart endpoint:
one PDF/DOCX, ≤10 MB enforced while streaming, locally extracted, then converted
through the server-only inference seam into a server-owned extraction draft.
GET/DELETE /api/resume/extraction read/remove the current unreviewed draft.
Raw file bytes and raw extracted text are never stored and never returned."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from .. import config, mock_data
from ..db.repository import Repository
from ..dependencies import get_current_user, get_repository
from ..schemas import ResumeDiagnoseRequest, ResumeDiagnoseResponse
from ..services.inference import generate_resume_questions
from ..services.resume_extraction import process_resume_upload

router = APIRouter(prefix="/resume", tags=["resume"])


# A session is required even though the route reads no stored record: in live
# mode it spends provider budget, and the Task 17 adaptive diagnostic is the
# user-scoped path (Task 24).
@router.post("/diagnose", response_model=ResumeDiagnoseResponse)
def diagnose(request: ResumeDiagnoseRequest, user: dict = Depends(get_current_user)) -> ResumeDiagnoseResponse:
    if config.mock_mode():
        return mock_data.mock_resume_diagnose(mock=True)
    questions = generate_resume_questions(request.resume_text, request.target_role, request.source_context)
    return ResumeDiagnoseResponse(questions=questions, mock=False)


def _public_extraction(row: dict) -> dict:
    draft = json.loads(row["draft_json"])
    return {
        "status": row["status"],
        "mock": bool(row["mock"]),
        "run_id": row["run_id"],
        "resume": {
            "file_name": row["resume_file_name"],
            "file_type": row["resume_file_type"],
            "size_bytes": row["resume_size_bytes"],
            "extraction_status": "extracted",
        },
        "parser_version": row["parser_version"],
        "schema_version": row["schema_version"],
        "created_at": row["created_at"],
        "expires_at": row["expires_at"],
        "fields": draft["fields"],
    }


@router.post("/upload")
async def upload_resume(
    file: UploadFile = File(...),
    user: dict = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
):
    return await process_resume_upload(file, user, repo)


@router.get("/extraction")
def get_extraction(user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    row = repo.get_usable_extraction_draft(user["id"])
    if row is None:
        raise HTTPException(status_code=404, detail="No current resume extraction draft.")
    return _public_extraction(row)


@router.delete("/extraction")
def delete_extraction(user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    return {"removed": repo.delete_resume_extraction(user["id"])}
