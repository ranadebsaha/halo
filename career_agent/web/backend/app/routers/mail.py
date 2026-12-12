from fastapi import APIRouter

from .. import config, mock_data
from ..schemas import MailTriageRequest, MailTriageResponse
from ..services.inference import generate_mail_triage

router = APIRouter(prefix="/mail", tags=["mail"])


@router.post("/triage", response_model=MailTriageResponse)
def triage(request: MailTriageRequest) -> MailTriageResponse:
    if config.mock_mode():
        return mock_data.mock_mail_triage(request.message, mock=True)
    payload = generate_mail_triage(request.message, request.source_context)
    return MailTriageResponse(
        status=payload.status, evidence=payload.evidence, checklist_48h=payload.checklist_48h, mock=False
    )
