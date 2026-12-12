from fastapi import APIRouter, Depends

from .. import config, mock_data
from ..dependencies import get_current_user
from ..schemas import JobMatchRequest, JobMatchResponse
from ..services.inference import generate_job_match

router = APIRouter(prefix="/jobs", tags=["jobs"])


# A session is required even though the route reads no stored record: in live
# mode it spends provider budget, so it is not an anonymous surface (Task 24).
@router.post("/match", response_model=JobMatchResponse)
def match(request: JobMatchRequest, user: dict = Depends(get_current_user)) -> JobMatchResponse:
    if config.mock_mode():
        return mock_data.mock_job_match(mock=True)
    payload = generate_job_match(request.resume_text, request.target_role, request.job_descriptions, request.source_context)
    return JobMatchResponse(gaps=payload.gaps, resources=payload.resources, mock=False)
