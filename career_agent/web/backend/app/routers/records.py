"""User-scoped local records API. Every route derives the data scope from the
server-resolved mock user (see app/dependencies.py), never from the request body."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from ..dependencies import get_current_user, get_repository
from ..db.repository import Repository
from ..record_schemas import (
    ApplicationCreate,
    ApplicationUpdate,
    DiagnosticAttemptCreate,
    EventCreate,
    MailTriageRecordCreate,
    OnboardingUpdate,
    OpportunityCreate,
    ProfileUpdate,
    ResumeMetadataCreate,
    RoadmapItemCreate,
    RoadmapItemUpdate,
    SocialDraftCreate,
    SourceCreate,
    TargetCreate,
)

router = APIRouter(prefix="/records", tags=["records"])


@router.put("/profile")
def put_profile(body: ProfileUpdate, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    return repo.upsert_profile(
        user["id"], body.headline, body.location, body.goal, body.work_mode, body.preparation_focus
    )


@router.get("/profile")
def get_profile(user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    return repo.get_profile(user["id"])


@router.put("/onboarding")
def put_onboarding(body: OnboardingUpdate, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    return repo.upsert_onboarding(user["id"], body.answers)


@router.get("/onboarding")
def get_onboarding(user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    return repo.get_onboarding(user["id"])


@router.post("/resume-metadata", status_code=201)
def post_resume_metadata(body: ResumeMetadataCreate, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    return repo.add_resume_metadata(user["id"], body.file_name, body.file_type, body.size_bytes, body.extraction_status)


@router.get("/resume-metadata")
def list_resume_metadata(user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    return repo.list_resume_metadata(user["id"])


@router.post("/targets", status_code=201)
def post_target(body: TargetCreate, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    return repo.add_target(user["id"], body.kind, body.value)


@router.get("/targets")
def list_targets(user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    return repo.list_targets(user["id"])


@router.delete("/targets/{record_id}", status_code=204)
def delete_target(record_id: int, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    if not repo.delete_scoped("targets", user["id"], record_id):
        raise HTTPException(status_code=404, detail="Target not found for this user.")


@router.post("/diagnostic-attempts", status_code=201)
def post_diagnostic(body: DiagnosticAttemptCreate, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    return repo.add_diagnostic_attempt(user["id"], body.role, body.answers)


@router.get("/diagnostic-attempts")
def list_diagnostics(user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    return repo.list_diagnostic_attempts(user["id"])


@router.post("/roadmap", status_code=201)
def post_roadmap(body: RoadmapItemCreate, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    source_id = _checked_source_id(repo, user["id"], body.source_id)
    return repo.add_roadmap_item(user["id"], body.title, source_id)


@router.get("/roadmap")
def list_roadmap(user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    return repo.list_roadmap_items(user["id"])


@router.patch("/roadmap/{record_id}")
def patch_roadmap(record_id: int, body: RoadmapItemUpdate, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    updated = repo.set_roadmap_done(user["id"], record_id, body.done)
    if updated is None:
        raise HTTPException(status_code=404, detail="Roadmap item not found for this user.")
    return updated


@router.delete("/roadmap/{record_id}", status_code=204)
def delete_roadmap(record_id: int, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    if not repo.delete_scoped("roadmap_items", user["id"], record_id):
        raise HTTPException(status_code=404, detail="Roadmap item not found for this user.")


@router.post("/sources", status_code=201)
def post_source(body: SourceCreate, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    return repo.add_source(user["id"], body.kind, body.title, body.url, body.note)


@router.get("/sources")
def list_sources(user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    return repo.list_sources(user["id"])


@router.delete("/sources/{record_id}", status_code=204)
def delete_source(record_id: int, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    if not repo.delete_scoped("sources", user["id"], record_id):
        raise HTTPException(status_code=404, detail="Source not found for this user.")


def _checked_source_id(repo: Repository, user_id: int, source_id: int | None) -> int | None:
    """A referenced source must belong to the same user; provenance stays explicit."""
    if source_id is not None and repo.get_source_for_user(user_id, source_id) is None:
        raise HTTPException(status_code=422, detail="source_id does not belong to this user.")
    return source_id


@router.post("/opportunities", status_code=201)
def post_opportunity(body: OpportunityCreate, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    source_id = _checked_source_id(repo, user["id"], body.source_id)
    return repo.add_opportunity(
        user["id"], body.title, body.organization, body.kind, body.status, body.url, body.date, body.note, source_id
    )


@router.get("/opportunities")
def list_opportunities(user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    return repo.list_opportunities(user["id"])


@router.delete("/opportunities/{record_id}", status_code=204)
def delete_opportunity(record_id: int, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    if not repo.delete_scoped("opportunities", user["id"], record_id):
        raise HTTPException(status_code=404, detail="Opportunity not found for this user.")


@router.post("/events", status_code=201)
def post_event(body: EventCreate, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    source_id = _checked_source_id(repo, user["id"], body.source_id)
    return repo.add_event(
        user["id"], body.title, body.start, body.end, body.location, body.url, body.reminder_minutes, source_id
    )


@router.get("/events")
def list_events(user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    return repo.list_events(user["id"])


@router.delete("/events/{record_id}", status_code=204)
def delete_event(record_id: int, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    if not repo.delete_scoped("events", user["id"], record_id):
        raise HTTPException(status_code=404, detail="Event not found for this user.")


@router.post("/applications", status_code=201)
def post_application(body: ApplicationCreate, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    return repo.add_application(user["id"], body.title, body.organization, body.status, body.url, body.date)


@router.get("/applications")
def list_applications(user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    return repo.list_applications(user["id"])


@router.patch("/applications/{record_id}")
def patch_application(record_id: int, body: ApplicationUpdate, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    updated = repo.update_application_status(user["id"], record_id, body.status)
    if updated is None:
        raise HTTPException(status_code=404, detail="Application not found for this user.")
    return updated


@router.delete("/applications/{record_id}", status_code=204)
def delete_application(record_id: int, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    if not repo.delete_scoped("applications", user["id"], record_id):
        raise HTTPException(status_code=404, detail="Application not found for this user.")


@router.post("/mail-triage", status_code=201)
def post_mail_triage(body: MailTriageRecordCreate, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    return repo.add_mail_triage(user["id"], body.status.value, body.evidence, body.message_ref)


@router.get("/mail-triage")
def list_mail_triage(user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    return repo.list_mail_triage(user["id"])


@router.delete("/mail-triage/{record_id}", status_code=204)
def delete_mail_triage(record_id: int, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    if not repo.delete_scoped("mail_triage", user["id"], record_id):
        raise HTTPException(status_code=404, detail="Mail triage record not found for this user.")


@router.post("/social-drafts", status_code=201)
def post_social_draft(body: SocialDraftCreate, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    # Drafts are only offered after a recorded selection/offer/win — enforced
    # server-side, not just hidden in the UI.
    if not repo.has_selection_record(user["id"]):
        raise HTTPException(
            status_code=422,
            detail="Record a selection, offer, or win first (Email Triage or the Activity Tracker) before drafting posts.",
        )
    return repo.add_social_draft(user["id"], body.platform, body.content)


@router.get("/social-drafts")
def list_social_drafts(user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    return repo.list_social_drafts(user["id"])


@router.delete("/social-drafts/{record_id}", status_code=204)
def delete_social_draft(record_id: int, user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    if not repo.delete_scoped("social_drafts", user["id"], record_id):
        raise HTTPException(status_code=404, detail="Social draft not found for this user.")


@router.delete("/me")
def delete_me(user: dict = Depends(get_current_user), repo: Repository = Depends(get_repository)):
    """Delete every record of the authenticated mock user, then the user row."""
    counts = repo.delete_all_for_user(user["id"])
    return {"deleted": counts}
