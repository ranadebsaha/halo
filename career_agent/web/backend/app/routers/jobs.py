from fastapi import APIRouter

from .. import config, mock_data
from ..schemas import JobMatchRequest, JobMatchResponse
from ..services.inference import require_connected

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.post("/match", response_model=JobMatchResponse)
def match(request: JobMatchRequest) -> JobMatchResponse:
    require_connected("/api/jobs/match")
    return mock_data.mock_job_match(mock=config.mock_mode())
