from fastapi import APIRouter

from .. import config, mock_data
from ..schemas import MailTriageRequest, MailTriageResponse
from ..services.inference import require_connected

router = APIRouter(prefix="/mail", tags=["mail"])


@router.post("/triage", response_model=MailTriageResponse)
def triage(request: MailTriageRequest) -> MailTriageResponse:
    require_connected("/api/mail/triage")
    return mock_data.mock_mail_triage(request.message, mock=config.mock_mode())
