"""Provider abstraction and typed structured inference. Mock mode never contacts a
provider. Real mode calls the private OpenAI-compatible endpoint whose settings are
read from the environment at request time (server-only, never sent to the client):
missing configuration raises ProviderConfigError (502), and malformed, ungrounded,
or schema-invalid model output raises ModelOutputError (also 502). No route returns
mock content labelled as live. Requests carry only the minimum necessary candidate
data from the request body plus the supplied source context."""

from __future__ import annotations

import httpx

from .. import config, mock_data
from ..schemas import (
    ACTIONABLE_STATUSES,
    CalendarEvent,
    ChatMessage,
    JobMatchPayload,
    MailTriagePayload,
    PostsDraftPayload,
    RoadmapSuggestPayload,
    RoadmapSuggestion,
    ResumeDiagnosePayload,
    Task,
)
from ..diagnostic_schemas import DiagnosticQuestionsPayload, DiagnosticResultPayload
from ..resume_schemas import ResumeExtractionPayload
from .agent import RESUME_EXTRACTION_SYSTEM, STRUCTURED_OUTPUT_NOTE, SYSTEM_PROMPT, TASK_INSTRUCTIONS
from .structured import ModelOutputError, parse_diagnostic_result, parse_resume_extraction, parse_typed, require_evidence_quoted, require_urls_grounded


class ProviderConfigError(RuntimeError):
    """Raised when real mode is enabled but the endpoint is not configured."""


MAX_CHAT_HISTORY_MESSAGES = 20
MAX_CHAT_HISTORY_CHARS = 24_000


def _endpoint() -> tuple[str, str, str | None]:
    base_url, model, api_key = config.model_endpoint()
    if not base_url or not model:
        raise ProviderConfigError(
            "Mock mode is disabled and the private endpoint is not configured: "
            f"set {config.MODEL_BASE_URL_ENV} and {config.MODEL_NAME_ENV} in the environment."
        )
    return base_url, model, api_key


def _chat_completion(messages: list[dict[str, str]], max_tokens: int = 1024) -> str:
    """Call the private endpoint and return the stripped assistant content."""
    base_url, model, api_key = _endpoint()
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    payload = {"model": model, "messages": messages, "temperature": 0.2, "max_tokens": max_tokens}
    try:
        response = httpx.post(f"{base_url}/chat/completions", headers=headers, json=payload, timeout=180.0)
        response.raise_for_status()
        content = str(response.json()["choices"][0]["message"]["content"]).strip()
    except (httpx.HTTPError, KeyError, TypeError, ValueError) as error:
        raise RuntimeError(f"Private model request failed: {error}") from error
    if not content:
        raise ModelOutputError("Private model returned an empty reply.")
    return content


def generate_chat(task: Task, messages: list[ChatMessage], source_context: str) -> str:
    """Return the assistant reply for a chat task. Mock mode never touches a provider."""
    if config.mock_mode():
        return mock_data.mock_chat_reply(task)

    try:
        last_user_index = max(index for index, message in enumerate(messages) if message.role == "user")
    except ValueError as error:
        raise ModelOutputError("Chat history must contain a user message.") from error

    # The API is stateless, so conversational memory comes from replaying recent
    # user/assistant turns. Never trust a browser-supplied system message, and
    # bound replay size so one long chat cannot exhaust the model context window.
    replay: list[ChatMessage] = []
    replay_chars = 0
    for message in reversed(messages[: last_user_index + 1]):
        if message.role not in {"user", "assistant"}:
            continue
        if replay_chars + len(message.content) > MAX_CHAT_HISTORY_CHARS and replay:
            break
        replay.append(message)
        replay_chars += len(message.content)
        if len(replay) >= MAX_CHAT_HISTORY_MESSAGES:
            break
    replay.reverse()

    chat_messages: list[dict[str, str]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
    ]
    for index, message in enumerate(replay):
        content = message.content
        if index == len(replay) - 1:
            content = (
                f"Task: {task.value}\n{TASK_INSTRUCTIONS[task]}\n\n"
                f"SOURCE CONTEXT:\n{source_context}\n\nREQUEST:\n{content}"
            )
        chat_messages.append({"role": message.role, "content": content})
    reply = _chat_completion(chat_messages)
    require_urls_grounded(reply, source_context)
    return reply


def _generate_payload(task: Task, request_body: str, source_context: str, shape: str) -> str:
    """Call the model for a structured task and return the raw reply text."""
    chat_messages: list[dict[str, str]] = [
        {"role": "system", "content": f"{SYSTEM_PROMPT}\n{STRUCTURED_OUTPUT_NOTE}"},
        {
            "role": "user",
            "content": (
                f"Task: {task.value}\n{TASK_INSTRUCTIONS[task]}\nExpected JSON shape: {shape}\n\n"
                f"SOURCE CONTEXT:\n{source_context}\n\nREQUEST:\n{request_body}"
            ),
        },
    ]
    return _chat_completion(chat_messages, max_tokens=2048)


# Structured workflows, in the Task 12 connection order.


def generate_resume_questions(resume_text: str, target_role: str, source_context: str) -> list[str]:
    raw = _generate_payload(
        Task.RESUME,
        f"RESUME:\n{resume_text}\n\nTARGET ROLE:\n{target_role}",
        source_context,
        '{"questions": ["scenario 1", "scenario 2", "scenario 3"]} — exactly 3 or 4 numbered scenario questions',
    )
    return parse_typed(raw, ResumeDiagnosePayload, source_context).questions


def generate_calendar_event(event: CalendarEvent, source_context: str) -> CalendarEvent:
    raw = _generate_payload(
        Task.CALENDAR,
        f"EVENT INPUT:\n{event.model_dump_json()}",
        source_context,
        '{"title": "...", "start": "...", "end": "...", "location": "...", "reminder_minutes": 1440, "url": "...", "notes": "..."}',
    )
    return parse_typed(raw, CalendarEvent, source_context)


def generate_job_match(resume_text: str, target_role: str, job_descriptions: list[str], source_context: str) -> JobMatchPayload:
    body = (
        f"RESUME:\n{resume_text}\n\nTARGET ROLE:\n{target_role}\n\nJOB DESCRIPTIONS:\n"
        + "\n---\n".join(job_descriptions)
    )
    raw = _generate_payload(
        Task.JOBS,
        body,
        source_context,
        '{"gaps": [{"skill": "...", "evidence": "..."}], "resources": ["..."]}',
    )
    return parse_typed(raw, JobMatchPayload, source_context)


def generate_mail_triage(message: str, source_context: str) -> MailTriagePayload:
    raw = _generate_payload(
        Task.MAIL,
        f"MESSAGE:\n{message}",
        source_context,
        '{"status": "one of Applied | Shortlisted | Coding Test | Interview Scheduled | Selected/Offer/Winner | Rejected",'
        ' "evidence": ["quote exact words from the message"], "checklist_48h": ["..."] or null}',
    )
    payload = parse_typed(raw, MailTriagePayload, source_context)
    require_evidence_quoted(payload.evidence, message)
    if payload.status in ACTIONABLE_STATUSES and not payload.checklist_48h:
        raise ModelOutputError(f"Actionable status {payload.status.value!r} must carry a 48-hour checklist.")
    if payload.status not in ACTIONABLE_STATUSES:
        payload.checklist_48h = None
    return payload


def generate_posts(status: str, details: str, source_context: str) -> PostsDraftPayload:
    raw = _generate_payload(
        Task.POSTS,
        f"STATUS: {status}\nDETAILS:\n{details}",
        source_context,
        '{"linkedin": "...", "x": "..."} — two clearly distinct drafts',
    )
    payload = parse_typed(raw, PostsDraftPayload, source_context)
    if payload.linkedin == payload.x:
        raise ModelOutputError("LinkedIn and X drafts must be distinct.")
    return payload


def generate_resume_extraction(resume_text: str) -> ResumeExtractionPayload:
    """Structured resume extraction through the server-only private endpoint.

    Only the bounded extracted resume text and the extraction schema are sent —
    no account records, activity, mail, or chat history. Real mode with missing
    endpoint configuration raises ProviderConfigError (502) via _endpoint()."""
    raw = _chat_completion(
        [
            {"role": "system", "content": f"{RESUME_EXTRACTION_SYSTEM}\n{STRUCTURED_OUTPUT_NOTE}"},
            {
                "role": "user",
                "content": (
                    "Extract the profile fields explicitly present in this resume text. Leave absent "
                    "fields empty; never infer. Use EXACTLY these keys and no others:\n"
                    '{"full_name": "string|null", "location": "string|null", '
                    '"experience_level": "fresher|experienced|null", '
                    '"links": [{"label": "string", "url": "https://..."}], '
                    '"education": [{"institution": "string", "degree": "string|null", "branch": "string|null", '
                    '"start_year": "YYYY|null", "end_year": "YYYY|null", "grade": "string|null"}], '
                    '"experience": [{"kind": "employment|internship", "organization": "string", "role": "string", '
                    '"location": "string|null", "start_date": "string|null", "end_date": "string|null", '
                    '"is_current": false, "description": "string|null"}], '
                    '"skills": ["string"], '
                    '"projects": [{"title": "string", "description": "string|null", "technologies": "comma-separated string|null", "url": "https://...|null"}], '
                    '"certifications": [{"title": "string", "issuer": "string|null", "issue_date": "string|null", "url": "https://...|null"}], '
                    '"achievements": [{"title": "string", "description": "string|null", "date": "string|null", "url": "https://...|null"}]}\n'
                    "Rules: education years are 4-digit years only (convert Aug 2023 to 2023); a CGPA/grade "
                    "goes in grade; an internship has kind internship; project technologies are ONE "
                    "comma-separated string, not a list; every url starts with https:// (add it when the "
                    "resume shows a bare domain); do not add keys such as name, company, title (outside "
                    "projects/certifications/achievements), cgpa, responsibilities, or a top-level note.\n\n"
                    "RESUME TEXT:\n" + resume_text
                ),
            },
        ],
        max_tokens=4096,
    )
    return parse_resume_extraction(raw)


def _profile_context_lines(profile: dict) -> str:
    skills = ", ".join(s.get("value", "") for s in (profile.get("skills") or []) if s.get("value"))
    education = "; ".join(
        f"{e.get('institution', '')} {e.get('degree') or ''}".strip() for e in (profile.get("education") or [])
    )
    experience = "; ".join(
        f"{e.get('role', '')} at {e.get('organization', '')} ({e.get('kind', '')})" for e in (profile.get("experience") or [])
    )
    projects = "; ".join(
        f"{p.get('title', '')} ({p.get('technologies') or ''})" for p in (profile.get("projects") or [])
    )
    return (
        f"Name: {profile.get('full_name') or ''}\nExperience level: {profile.get('experience_level') or ''}\n"
        f"Skills: {skills}\nEducation: {education}\nExperience: {experience}\nProjects: {projects}\n"
        f"Target roles: {', '.join(profile.get('target_roles') or [])}\nGoal: {profile.get('goal') or ''}"
    )


def generate_diagnostic_questions(
    *,
    mode: str,
    target_role: str | None,
    profile: dict,
    rubric_dimensions: list[dict],
    correction: str | None = None,
) -> DiagnosticQuestionsPayload:
    """Live session start: the model writes this session's questions from the
    reviewed profile. Each question must name one rubric dimension (keys are
    validated server-side); the server assigns ids and order."""
    dimension_lines = "\n".join(f"- key={d['key']} label={d['label']}" for d in rubric_dimensions)
    raw = _chat_completion(
        [
            {"role": "system", "content": f"{SYSTEM_PROMPT}\n{STRUCTURED_OUTPUT_NOTE}"},
            {
                "role": "user",
                "content": (
                    f"Mode: {mode}. Target role: {target_role or 'none (career discovery)'}.\n"
                    "Write exactly 6 scenario-based diagnostic questions for this candidate, based only "
                    "on their reviewed profile below. Questions must be answerable from the candidate's "
                    "own experience, ask one thing each, and never promise outcomes. Cover every "
                    "dimension at least once; later questions may build on the profile's projects and "
                    "experience.\n\n"
                    f"DIMENSIONS (use these keys exactly):\n{dimension_lines}\n\n"
                    + (f"IMPORTANT CORRECTION: {correction}\n\n" if correction else "")
                    + 'Return exactly: {"questions": [{"prompt": "...", "dimension": "<key>", '
                    '"answer_mode": "text|code"}]}\n\n'
                    "PROFILE:\n" + _profile_context_lines(profile)
                ),
            },
        ],
        max_tokens=2048,
    )
    return parse_typed(raw, DiagnosticQuestionsPayload, _profile_context_lines(profile))


def generate_diagnostic_assessment(
    *,
    mode: str,
    target_role: str | None,
    profile: dict,
    questions: list[dict],
    answers: dict[str, str],
    rubric_dimensions: list[dict],
    career_families: list[str],
) -> DiagnosticResultPayload:
    """Live diagnostic completion: the model assesses the recorded answers
    against the reviewed profile and, for career_discovery, ranks the career
    paths. Only the session's own questions/answers and the reviewed-profile
    summary are sent. Server-side validation (rubric keys, quoted evidence,
    known families) happens in services/diagnostic.build_model_result."""
    prompt_by_id = {q["question_id"]: q["prompt"] for q in questions}
    qa_lines = [
        f"Q ({qid}): {prompt_by_id.get(qid, qid)}\nA: {answers[qid]}" for qid in answers
    ]
    dimension_lines = "\n".join(
        f"- key={d['key']} label={d['label']} rule={d['rule']}" for d in rubric_dimensions
    )
    families = ", ".join(career_families)
    context = (
        "PROFILE:\n" + _profile_context_lines(profile) + "\n\n"
        "QUESTIONS AND RECORDED ANSWERS:\n" + "\n\n".join(qa_lines)
    )
    raw = _chat_completion(
        [
            {"role": "system", "content": f"{SYSTEM_PROMPT}\n{STRUCTURED_OUTPUT_NOTE}"},
            {
                "role": "user",
                "content": (
                    f"Mode: {mode}. Target role: {target_role or 'none'}.\n"
                    "Assess this candidate ONLY from the profile and recorded answers below. "
                    "Never invent experience, skills, demand, or outcomes.\n\n"
                    f"DIMENSIONS (return exactly these keys):\n{dimension_lines}\n\n"
                    "For each dimension return its level (evidenced, partially_evidenced, or "
                    "not_evidenced) and evidence lines that QUOTE the candidate's exact words "
                    "from their answers (copy a short exact phrase in each evidence line). "
                    "Judge by content, never by length: any recorded answer counts as evidence "
                    "for its dimension — a full thought (five or more words) is evidenced, a "
                    "one-or-two-word fragment is partially_evidenced, and only a dimension with "
                    "no recorded answer at all is not_evidenced.\n\n"
                    + (
                        f"For career paths, rank at most 5 families chosen ONLY from this list: {families}. "
                        "For each, why must cite the candidate's own skills or quoted answer evidence, "
                        "and evidence_gaps must name what recorded evidence is missing. "
                        if mode == "career_discovery"
                        else "This is a goal diagnostic: return an empty career_paths list. "
                    )
                    + 'Return exactly: {"dimensions": [{"key": "...", "level": "...", "evidence": ["..."]}], '
                    '"career_paths": [{"family": "...", "why": ["..."], "evidence_gaps": ["..."]}]}\n\n'
                    + context
                ),
            },
        ],
        max_tokens=3072,
    )
    return parse_diagnostic_result(raw, context)


def generate_roadmap_suggestions(goal: str, target_role: str, source_context: str) -> list[RoadmapSuggestion]:
    role_line = f"\nTARGET ROLE:\n{target_role}" if target_role.strip() else ""
    raw = _chat_completion(
        [
            {"role": "system", "content": f"{SYSTEM_PROMPT}\n{STRUCTURED_OUTPUT_NOTE}"},
            {
                "role": "user",
                "content": (
                    "Suggest a small prioritized set of roadmap actions grounded only in the supplied "
                    'source context. Expected JSON shape: {"suggestions": [{"title": "...", "source_url": "..."}]} '
                    "— each source_url must be copied verbatim from the source context.\n\n"
                    f"GOAL:\n{goal}{role_line}\n\nSOURCE CONTEXT:\n{source_context}"
                ),
            },
        ],
        max_tokens=2048,
    )
    payload = parse_typed(raw, RoadmapSuggestPayload, source_context)
    for suggestion in payload.suggestions:
        if not suggestion.source_url:
            raise ModelOutputError("Each roadmap suggestion must name the source URL it comes from.")
    return payload.suggestions
