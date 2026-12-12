from fastapi import APIRouter, Depends

from .. import config, mock_data
from ..dependencies import get_current_user
from ..schemas import MailTriageRequest, MailTriageResponse
from ..services.inference import generate_mail_triage

router = APIRouter(prefix="/mail", tags=["mail"])


# A session is required even though the route reads no stored record: in live
# mode it spends provider budget (Task 24). Gmail is still not connected; the
# user pastes the message.
@router.post("/triage", response_model=MailTriageResponse)
def triage(request: MailTriageRequest, user: dict = Depends(get_current_user)) -> MailTriageResponse:
    if config.mock_mode():
        return mock_data.mock_mail_triage(request.message, mock=True)
    payload = generate_mail_triage(request.message, request.source_context)
    return MailTriageResponse(
        status=payload.status, evidence=payload.evidence, checklist_48h=payload.checklist_48h, mock=False
    )
