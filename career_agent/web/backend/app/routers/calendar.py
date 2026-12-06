from urllib.parse import urlencode

from fastapi import APIRouter, Depends
from fastapi.responses import PlainTextResponse

from .. import config
from ..schemas import CalendarEvent, CalendarRequest, CalendarResponse
from ..services.calendar import build_ics
from ..services.inference import require_connected

router = APIRouter(prefix="/calendar", tags=["calendar"])


@router.post("", response_model=CalendarResponse)
def calendar(request: CalendarRequest) -> CalendarResponse:
    require_connected("/api/calendar")
    # Mock mode echoes the already schema-validated event the candidate entered;
    # the .ics URL is built from that same validated payload.
    query = urlencode(request.event.model_dump())
    return CalendarResponse(event=request.event, ics_url=f"/api/calendar/ics?{query}", mock=config.mock_mode())


@router.get("/ics")
def ics(event: CalendarEvent = Depends()) -> PlainTextResponse:
    return PlainTextResponse(
        build_ics(event),
        media_type="text/calendar",
        headers={"Content-Disposition": "attachment; filename=rds-career-atlas-event.ics"},
    )
