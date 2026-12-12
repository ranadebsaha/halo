from fastapi import APIRouter

from .. import config, mock_data
from ..schemas import JobMatchRequest, JobMatchResponse
from ..services.inference import generate_job_match

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.post("/match", response_model=JobMatchResponse)
def match(request: JobMatchRequest) -> JobMatchResponse:
    if config.mock_mode():
        return mock_data.mock_job_match(mock=True)
    payload = generate_job_match(request.resume_text, request.target_role, request.job_descriptions, request.source_context)
    return JobMatchResponse(gaps=payload.gaps, resources=payload.resources, mock=False)
