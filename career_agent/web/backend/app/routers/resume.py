from fastapi import APIRouter

from .. import config, mock_data
from ..schemas import ResumeDiagnoseRequest, ResumeDiagnoseResponse
from ..services.inference import require_connected

router = APIRouter(prefix="/resume", tags=["resume"])


@router.post("/diagnose", response_model=ResumeDiagnoseResponse)
def diagnose(request: ResumeDiagnoseRequest) -> ResumeDiagnoseResponse:
    require_connected("/api/resume/diagnose")
    return mock_data.mock_resume_diagnose(mock=config.mock_mode())
