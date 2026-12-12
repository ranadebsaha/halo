from app import mock_data
from app.schemas import (
    JobMatchResponse,
    MailStatus,
    MailTriageResponse,
    PostsDraftResponse,
    ResumeDiagnoseResponse,
    RoadmapSuggestResponse,
    Task,
)


def test_mock_resume_questions_are_three_or_four():
    response = mock_data.mock_resume_diagnose(mock=True)
    assert isinstance(response, ResumeDiagnoseResponse)
    assert 3 <= len(response.questions) <= 4


def test_mock_job_match_satisfies_schema():
    response = mock_data.mock_job_match(mock=True)
    assert isinstance(response, JobMatchResponse)
    assert response.gaps and response.resources
    assert all(gap.skill and gap.evidence for gap in response.gaps)


def test_mock_mail_triage_actionable_status_has_checklist():
    response = mock_data.mock_mail_triage("Your interview is scheduled for Dec 12 at 10:00.", mock=True)
    assert isinstance(response, MailTriageResponse)
    assert response.status == MailStatus.INTERVIEW
    assert response.checklist_48h, "actionable mock status must carry a 48-hour checklist"


def test_mock_mail_triage_non_actionable_status_has_no_checklist():
    response = mock_data.mock_mail_triage("Congratulations, you have been selected!", mock=True)
    assert response.status == MailStatus.SELECTED
    assert response.checklist_48h is None
    default = mock_data.mock_mail_triage("We received your application.", mock=True)
    assert default.status == MailStatus.APPLIED
    assert default.checklist_48h is None


def test_mock_posts_are_distinct():
    response = mock_data.mock_posts(mock=True)
    assert isinstance(response, PostsDraftResponse)
    assert response.linkedin != response.x


def test_mock_chat_reply_exists_for_every_task():
    for task in Task:
        assert mock_data.mock_chat_reply(task)


def test_mock_roadmap_suggest_satisfies_schema():
    response = mock_data.mock_roadmap_suggest(mock=True)
    assert isinstance(response, RoadmapSuggestResponse)
    assert response.suggestions
    assert all(s.title for s in response.suggestions)
