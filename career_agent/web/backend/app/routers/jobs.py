from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field

from .. import config, mock_data
from ..db.repository import Repository
from ..dependencies import get_current_user, get_repository
from ..record_schemas import StrictModel
from ..schemas import JobMatchRequest, JobMatchResponse
from ..services.inference import generate_job_match
from ..services.job_discovery import JobSearchNotConfigured, discover_jobs
from ..services.jobs import build_jobs_for_you

router = APIRouter(prefix="/jobs", tags=["jobs"])


class JobDiscoverRequest(StrictModel):
    role: str | None = Field(default=None, max_length=200)


@router.post("/discover")
def discover(body: JobDiscoverRequest, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)) -> dict:
    """Search the web for real postings for the user's goal/profile and rank
    them by evidence coverage. Requires a search provider key server-side;
    without one it fails clearly and shows no invented jobs."""
    try:
        return discover_jobs(repo, user["id"], body.role.strip() if body.role else None)
    except JobSearchNotConfigured as error:
        raise HTTPException(status_code=503, detail=str(error)) from error


@router.get("/for-you")
def for_you(user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)) -> dict:
    """Saved opportunities ordered by the user's own recorded profile.

    A pure read of persisted records (reviewed profile, targets, saved
    opportunities): no resume paste, no provider call, nothing fetched or
    invented. Works the same in mock and live mode."""
    return build_jobs_for_you(repo, user["id"], mock=config.mock_mode())


# A session is required even though the route reads no stored record: in live
# mode it spends provider budget, so it is not an anonymous surface (Task 24).
@router.post("/match", response_model=JobMatchResponse)
def match(request: JobMatchRequest, user: dict = Depends(get_current_user)) -> JobMatchResponse:
    if config.mock_mode():
        return mock_data.mock_job_match(mock=True)
    payload = generate_job_match(request.resume_text, request.target_role, request.job_descriptions, request.source_context)
    return JobMatchResponse(gaps=payload.gaps, resources=payload.resources, mock=False)
