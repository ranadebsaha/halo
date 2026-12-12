from urllib.parse import urlencode

from fastapi import APIRouter, Depends
from fastapi.responses import PlainTextResponse

from .. import config
from ..schemas import CalendarEvent, CalendarRequest, CalendarResponse
from ..services.calendar import build_ics
from ..services.inference import generate_calendar_event

router = APIRouter(prefix="/calendar", tags=["calendar"])


@router.post("", response_model=CalendarResponse)
def calendar(request: CalendarRequest) -> CalendarResponse:
    # Mock mode echoes the candidate's own schema-validated event; live mode has the
    # model emit the strict calendar JSON, which is then schema-validated and
    # grounding-checked before the .ics URL is built from that same validated payload.
    if config.mock_mode():
        event = request.event
    else:
        event = generate_calendar_event(request.event, request.source_context)
    query = urlencode(event.model_dump())
    return CalendarResponse(event=event, ics_url=f"/api/calendar/ics?{query}", mock=config.mock_mode())


@router.get("/ics")
def ics(event: CalendarEvent = Depends()) -> PlainTextResponse:
    return PlainTextResponse(
        build_ics(event),
        media_type="text/calendar",
        headers={"Content-Disposition": "attachment; filename=rds-career-atlas-event.ics"},
    )
