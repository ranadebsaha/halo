from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import PlainTextResponse

from .. import config
from ..db.repository import Repository
from ..dependencies import get_current_user, get_repository
from ..schemas import CalendarEvent, CalendarRequest, CalendarResponse
from ..services.calendar import build_ics
from ..services.calendar_workspace import MONTH_PATTERN, build_calendar_workspace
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


@router.get("/workspace")
def workspace(
    month: str | None = Query(default=None, pattern=MONTH_PATTERN, description="Month to view, YYYY-MM"),
    user: dict = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
):
    """Task 23: authenticated month, agenda, learning-plan and history read.

    Server-derived from the user's own persisted records; it never calls a
    provider and never writes. An impossible month is a 422, not an empty view.
    """
    try:
        return build_calendar_workspace(repo, user["id"], month, mock=config.mock_mode())
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/ics")
def ics(event: CalendarEvent = Depends()) -> PlainTextResponse:
    return PlainTextResponse(
        build_ics(event),
        media_type="text/calendar",
        headers={"Content-Disposition": "attachment; filename=rds-career-atlas-event.ics"},
    )
