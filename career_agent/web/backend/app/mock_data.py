"""Deterministic mock fixtures returned while mock mode is enabled."""

from __future__ import annotations

import re

from .resume_schemas import (
    ExtractedAchievement,
    ExtractedCertification,
    ExtractedEducation,
    ExtractedExperience,
    ExtractedLink,
    ExtractedProject,
    ResumeExtractionPayload,
)
from .schemas import (
    ACTIONABLE_STATUSES,
    ChatResponse,
    JobMatchResponse,
    MailStatus,
    MailTriageResponse,
    PostsDraftResponse,
    ResumeDiagnoseResponse,
    RoadmapSuggestion,
    RoadmapSuggestResponse,
    SkillGap,
    Task,
)

MOCK_CHAT_REPLIES: dict[Task, str] = {
    Task.GUIDANCE: (
        "Mock guidance: based only on the supplied source context, target the roles listed there "
        "and close the gaps with the referenced playlists and NPTEL modules before applying."
    ),
    Task.RESUME: (
        "Mock diagnostic: the resume matches the target role on communication but the supplied "
        "context shows gaps in the required tooling; answer the numbered questions to proceed."
    ),
    Task.JOBS: (
        "Mock match: the supplied job descriptions require skills not evidenced in the resume; "
        "see the gap list for the exact items."
    ),
    Task.CALENDAR: (
        "Mock calendar: emit the JSON payload with title, start, end, location, "
        "reminder_minutes, url, and notes for the event in the source context."
    ),
    Task.MAIL: (
        "Mock triage: classify the message into one of the six statuses and attach the 48-hour "
        "checklist when the status is actionable."
    ),
    Task.POSTS: "Mock drafts: produce clearly distinct LinkedIn and X posts for the selection.",
}

MOCK_RESUME_QUESTIONS = [
    "Scenario 1: a deadline moved up — how do you re-plan your week against the target role's expectations?",
    "Scenario 2: a teammate's code blocks your task — what do you do first, and why?",
    "Scenario 3: you must learn a tool from the supplied playlist in two days — what is your plan?",
    "Scenario 4: an interviewer asks about a project not on your resume — how do you answer honestly?",
]

MOCK_JOB_MATCH = JobMatchResponse(
    gaps=[
        SkillGap(skill="Data structures and algorithms", evidence="Required by the supplied job description; not evidenced in the resume."),
        SkillGap(skill="Version control collaboration", evidence="The supplied JD lists team workflows; the resume shows only solo projects."),
    ],
    resources=[
        "Supplied playlist video index 3: 'Arrays and two-pointer patterns' (URL from source context).",
        "Supplied NPTEL module on algorithms (course facts from source context only).",
    ],
    mock=True,
)

# Deterministic 48-hour preparation checklist attached to actionable mail statuses.
CHECKLIST_48H = [
    "Re-read the supplied job description and your resume bullets.",
    "Prepare three STAR stories from supplied project context.",
    "Run one timed mock DSA question from the supplied practice source.",
    "Confirm the meeting link and time zone.",
]

# Keyword rules for the deterministic mock classifier, checked in priority order.
# Each rule names the status it maps to and the keywords that trigger it; the
# matched keywords become the evidence, so the mock never invents facts.
MAIL_KEYWORD_RULES: list[tuple[MailStatus, tuple[str, ...]]] = [
    (MailStatus.INTERVIEW, ("interview",)),
    (MailStatus.CODING_TEST, ("coding test", "assessment")),
    (MailStatus.SHORTLISTED, ("shortlist",)),
    (MailStatus.REJECTED, ("reject",)),
    (MailStatus.SELECTED, ("selected", "offer", "winner", "congratulations")),
]

MOCK_POSTS = PostsDraftResponse(
    linkedin=(
        "Mock LinkedIn draft: excited to share that I've been selected for the graduate role "
        "described in the supplied context. Grateful to the organizers — details in the post."
    ),
    x=(
        "Mock X draft: selected for the graduate role! Short version: prepare, practice, apply. "
        "Full details in the linked post."
    ),
    mock=True,
)


def mock_chat_reply(task: Task) -> str:
    return MOCK_CHAT_REPLIES[task]


def mock_chat_response(task: Task, mock: bool) -> ChatResponse:
    return ChatResponse(task=task, reply=mock_chat_reply(task), mock=mock)


def mock_resume_diagnose(mock: bool) -> ResumeDiagnoseResponse:
    return ResumeDiagnoseResponse(questions=list(MOCK_RESUME_QUESTIONS), mock=mock)


def mock_job_match(mock: bool) -> JobMatchResponse:
    return MOCK_JOB_MATCH.model_copy(update={"mock": mock})


def mock_mail_triage(message: str, mock: bool) -> MailTriageResponse:
    """Deterministic local classification: keyword rules over the pasted message.

    Mock mode never contacts a model; the status comes only from keywords the
    candidate's message actually contains, and the 48-hour checklist is attached
    exactly to the actionable statuses.
    """
    lowered = message.lower()
    for status, keywords in MAIL_KEYWORD_RULES:
        matched = [kw for kw in keywords if kw in lowered]
        if matched:
            evidence = [f"Message contains {', '.join(repr(kw) for kw in matched)}."]
            checklist = list(CHECKLIST_48H) if status in ACTIONABLE_STATUSES else None
            return MailTriageResponse(status=status, evidence=evidence, checklist_48h=checklist, mock=mock)
    return MailTriageResponse(
        status=MailStatus.APPLIED,
        evidence=["No actionable keyword found; defaulting to Applied."],
        checklist_48h=None,
        mock=mock,
    )


def mock_posts(mock: bool) -> PostsDraftResponse:
    return MOCK_POSTS.model_copy(update={"mock": mock})


MOCK_ROADMAP_SUGGESTIONS = RoadmapSuggestResponse(
    suggestions=[
        RoadmapSuggestion(
            title="Mock suggestion: work through the supplied playlist videos in index order.",
            source_url="",
        ),
        RoadmapSuggestion(
            title="Mock suggestion: complete the supplied NPTEL module material named in the source context.",
            source_url="",
        ),
    ],
    mock=True,
)


def mock_roadmap_suggest(mock: bool) -> RoadmapSuggestResponse:
    return MOCK_ROADMAP_SUGGESTIONS.model_copy(update={"mock": mock})


_URL_LINE_RE = re.compile(r"https://[^\s\"'<>)\]]+", re.IGNORECASE)


_SECTION_ALIASES = {
    "education": "education",
    "academic background": "education",
    "academics": "education",
    "experience": "experience",
    "work experience": "experience",
    "professional experience": "experience",
    "employment history": "experience",
    "internship": "experience",
    "internships": "experience",
    "experience & internships": "experience",
    "projects": "projects",
    "personal projects": "projects",
    "key projects": "projects",
    "skills": "skills",
    "technical skills": "skills",
    "core skills": "skills",
    "skills & technologies": "skills",
    "technologies": "skills",
    "certifications": "certifications",
    "certificates": "certifications",
    "achievements": "achievements",
    "awards": "achievements",
    "achievements & awards": "achievements",
    "summary": "summary",
    "profile": "summary",
    "objective": "summary",
    "contact": "contact",
    "links": "links",
}

_YEAR_RANGE_RE = re.compile(r"(19|20)\d{2}\s*(?:-|–|—|to)\s*((?:19|20)\d{2}|present|current)", re.IGNORECASE)
_YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")
_DATE_RANGE_RE = re.compile(
    r"((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}|\d{4}-\d{2})"
    r"\s*(?:-|–|—|to)\s*"
    r"((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}|\d{4}-\d{2}|present|current)",
    re.IGNORECASE,
)
_DEGREE_RE = re.compile(
    r"\b(B\.?\s?Tech|B\.?\s?E\.?|M\.?\s?Tech|M\.?\s?E\.?|B\.?\s?Sc|M\.?\s?Sc|BCA|MCA|Bachelor[^,|]*|Master[^,|]*|MBA|B\.?Com|M\.?Com|Ph\.?D|Diploma[^,|]*|Higher Secondary|Secondary School|Class XII|Class X)\b",
    re.IGNORECASE,
)
_INSTITUTION_RE = re.compile(r"university|college|institute|school|academy|polytechnic", re.IGNORECASE)


def _clean_line(line: str) -> str:
    return line.strip().lstrip("•-*–· ").strip()


def _section_of(line: str) -> str | None:
    key = re.sub(r"[^a-z& ]", "", line.strip().lower().rstrip(":")).strip()
    key = re.sub(r"\s+", " ", key)
    return _SECTION_ALIASES.get(key)


def _split_skills(text: str) -> list[str]:
    parts = re.split(r"[,•|·;/]|\s{2,}", text)
    out: list[str] = []
    for part in parts:
        value = part.strip(" .-")
        if value and len(value) <= 60 and value.casefold() not in {s.casefold() for s in out}:
            out.append(value)
    return out


def mock_resume_extraction(resume_text: str) -> ResumeExtractionPayload:
    """Deterministic local extraction used only in mock mode (no provider is
    contacted). It is a section-based parser, not a model: it maps evidence
    literally present under EDUCATION / EXPERIENCE / INTERNSHIP / PROJECTS /
    SKILLS / CERTIFICATIONS / ACHIEVEMENTS headings, plus `Skills:`-style
    inline lines. Anything absent stays empty. The response is always
    marked mock by the caller, so this never poses as live extraction."""
    raw_lines = [line.strip() for line in resume_text.splitlines() if line.strip()]
    lines = [_clean_line(line) for line in raw_lines]
    full_name = lines[0][:200] if lines else None
    if full_name and (_section_of(full_name) or "@" in full_name or full_name.lower().startswith(("http", "www."))):
        full_name = None

    location: str | None = None
    skills: list[str] = []
    links: list[ExtractedLink] = []
    education: list[ExtractedEducation] = []
    experience: list[ExtractedExperience] = []
    projects: list[ExtractedProject] = []
    certifications: list[ExtractedCertification] = []
    achievements: list[ExtractedAchievement] = []
    explicit_fresher = False

    section: str | None = None
    current_edu: dict | None = None
    current_exp: dict | None = None
    current_proj: dict | None = None

    def flush_edu() -> None:
        nonlocal current_edu
        if current_edu and current_edu.get("institution"):
            education.append(ExtractedEducation(**{k: v for k, v in current_edu.items() if v is not None}))
        current_edu = None

    def flush_exp() -> None:
        nonlocal current_exp
        if current_exp and current_exp.get("organization") and current_exp.get("role"):
            desc = " ".join(current_exp.pop("_desc", [])).strip()[:2000] or None
            current_exp["description"] = desc
            experience.append(ExtractedExperience(**{k: v for k, v in current_exp.items() if v is not None or k == "description"}))
        current_exp = None

    def flush_proj() -> None:
        nonlocal current_proj
        if current_proj and current_proj.get("title"):
            desc = " ".join(current_proj.pop("_desc", [])).strip()[:4000] or None
            current_proj["description"] = desc
            projects.append(ExtractedProject(**{k: v for k, v in current_proj.items() if v is not None or k == "description"}))
        current_proj = None

    for line in lines[1:] if full_name else lines:
        low = line.lower()
        new_section = _section_of(line)
        if new_section is not None:
            flush_edu(); flush_exp(); flush_proj()
            section = new_section
            continue
        if "fresher" in low or "final year" in low or "final-year" in low:
            explicit_fresher = True
        if low.startswith(("location", "based in", "address")) and ":" in line:
            location = line.split(":", 1)[1].strip()[:200] or location
            continue
        if low.startswith(("skills", "technical skills")) and ":" in line:
            skills.extend(s for s in _split_skills(line.split(":", 1)[1]) if s.casefold() not in {x.casefold() for x in skills})
            continue

        if section == "skills":
            for s in _split_skills(line):
                if s.casefold() not in {x.casefold() for x in skills}:
                    skills.append(s)
            continue

        if section == "education":
            years = _YEAR_RE.findall(line)
            year_range = _YEAR_RANGE_RE.search(line)
            grade_match = re.search(r"(CGPA|GPA|marks?|score)[:\s]*([0-9]+(?:\.[0-9]+)?\s*(?:/\s*[0-9.]+|%)?)", line, re.IGNORECASE)
            degree_match = _DEGREE_RE.search(line)
            # A new entry starts at a new institution, or at a degree line when
            # the current entry already has a degree. A degree line right after
            # an institution line belongs to that same entry.
            starts_new = bool(_INSTITUTION_RE.search(line)) or bool(
                degree_match and current_edu and current_edu.get("degree")
            )
            if starts_new and current_edu and current_edu.get("institution"):
                flush_edu()
            if current_edu is None:
                current_edu = {"institution": None, "degree": None, "branch": None, "start_year": None, "end_year": None, "grade": None}
            cleaned = _YEAR_RANGE_RE.sub("", line).strip(" ,|·-")
            if _INSTITUTION_RE.search(line) and not current_edu.get("institution"):
                inst = cleaned
                if degree_match:
                    inst = cleaned[: degree_match.start()].strip(" ,|·-") or cleaned
                current_edu["institution"] = inst[:200]
            if degree_match and not current_edu.get("degree"):
                current_edu["degree"] = degree_match.group(0).strip()[:200]
                rest = cleaned[degree_match.end():].strip(" ,|·-()")
                # "B.Tech in Computer Science" / "B.Tech, CSE" -> branch
                branch = re.sub(r"^in\s+", "", rest, flags=re.IGNORECASE).strip()
                branch = re.split(r"\b(?:CGPA|GPA|marks?|score)\b", branch, flags=re.IGNORECASE)[0].strip(" ,|·-")
                if branch and not current_edu.get("branch") and len(branch) <= 200 and not _YEAR_RE.search(branch):
                    current_edu["branch"] = branch[:200]
            if year_range:
                current_edu["start_year"] = re.search(r"(?:19|20)\d{2}", year_range.group(0)).group(0)  # type: ignore[union-attr]
                end = year_range.group(2)
                current_edu["end_year"] = end if re.fullmatch(r"(?:19|20)\d{2}", end or "") else None
            elif years:
                if current_edu.get("end_year") is None:
                    current_edu["end_year"] = years[-1]
                if len(years) > 1 and current_edu.get("start_year") is None:
                    current_edu["start_year"] = years[0]
            if grade_match and not current_edu.get("grade"):
                current_edu["grade"] = f"{grade_match.group(1)} {grade_match.group(2)}".strip()[:50]
            continue

        if section == "experience":
            date_range = _DATE_RANGE_RE.search(line)
            is_current = bool(re.search(r"\bpresent\b|\bcurrent\b", low)) and date_range is not None
            # A role/org line: contains a separator or a role keyword and is not a bullet detail.
            # A line that is only a date range belongs to the current entry, never starts one.
            roleish = bool(re.search(r"intern|engineer|developer|analyst|designer|manager|consultant|associate|executive|trainee|assistant|developer|programmer|scientist", low))
            text_without_date = _DATE_RANGE_RE.sub("", line).strip(" ,|·-")
            starts_new = bool(text_without_date) and (roleish or ("|" in line or " at " in low or " - " in line or " – " in line))
            is_bullet_detail = line.startswith(("-", "•")) or (current_exp is not None and not starts_new and not date_range)
            if starts_new and not is_bullet_detail:
                # "Role title" on one line and "Organization 2023 - 2024" on the
                # next: the second line completes the entry instead of starting
                # a duplicate one with the organization as its own role.
                has_separator = any(sep in text_without_date for sep in (" | ", " - ", " – ", " — ", ", ")) or bool(
                    re.search(r"\s+at\s+", text_without_date, flags=re.IGNORECASE)
                )
                if (
                    not has_separator
                    and current_exp is not None
                    and current_exp.get("organization") == "Organization not stated"
                    and not roleish
                ):
                    current_exp["organization"] = text_without_date[:200]
                    if date_range:
                        current_exp["start_date"] = date_range.group(1)[:20]
                        current_exp["end_date"] = None if is_current else date_range.group(2)[:20]
                        current_exp["is_current"] = is_current
                    continue
                flush_exp()
                kind = "internship" if "intern" in low else "employment"
                text = _DATE_RANGE_RE.sub("", line).strip(" ,|·-")
                role, org = text, ""
                for sep in (" at ", " | ", " - ", " – ", " — ", ", "):
                    if sep in (f" {text} " if sep == " at " else text) or sep in text:
                        parts = text.split(sep, 1) if sep != " at " else re.split(r"\s+at\s+", text, maxsplit=1, flags=re.IGNORECASE)
                        if len(parts) == 2 and parts[0].strip() and parts[1].strip():
                            role, org = parts[0].strip(), parts[1].strip()
                            break
                if not org:
                    # Only one side was stated: keep it in its own slot and mark
                    # the other plainly instead of duplicating the same text.
                    org, role = ("Organization not stated", text) if roleish else (text, "Role not stated")
                current_exp = {
                    "kind": kind, "organization": org[:200], "role": role[:200], "location": None,
                    "start_date": None, "end_date": None, "is_current": is_current, "_desc": [],
                }
                if date_range:
                    current_exp["start_date"] = date_range.group(1)[:20]
                    current_exp["end_date"] = None if is_current else date_range.group(2)[:20]
            elif current_exp is not None:
                if date_range and not current_exp.get("start_date"):
                    current_exp["start_date"] = date_range.group(1)[:20]
                    current_exp["end_date"] = None if is_current else date_range.group(2)[:20]
                    current_exp["is_current"] = is_current
                else:
                    current_exp["_desc"].append(line)
            continue

        if section == "projects":
            tech_match = re.search(r"(tech(?:nologies)?|stack|built with)[:\s]+(.+)$", line, re.IGNORECASE)
            if tech_match and current_proj is not None:
                current_proj["technologies"] = tech_match.group(2).strip()[:500]
            elif current_proj is None or (line and not line.startswith(("-", "•")) and len(line) <= 120 and current_proj.get("_desc")):
                flush_proj()
                current_proj = {"title": line[:200], "technologies": None, "url": None, "_desc": []}
            elif current_proj is not None:
                current_proj["_desc"].append(line)
            continue

        if section == "certifications":
            certifications.append(ExtractedCertification(title=line[:200]))
            continue
        if section == "achievements":
            achievements.append(ExtractedAchievement(title=line[:200]))
            continue

    flush_edu(); flush_exp(); flush_proj()

    for match in _URL_LINE_RE.finditer(resume_text):
        url = match.group(0).rstrip(".,;:")
        host = url.split("/")[2].lower() if url.count("/") >= 3 else ""
        if "github.com" in host:
            label = "GitHub"
        elif "linkedin.com" in host:
            label = "LinkedIn"
        else:
            label = "Portfolio"
        if all(existing.url != url for existing in links):
            links.append(ExtractedLink(label=label, url=url))

    # Attach a portfolio URL found in the text to a project without one is
    # inference, so project URLs stay empty unless stated on the project line.

    experience_level = "experienced" if experience else ("fresher" if explicit_fresher else None)
    return ResumeExtractionPayload(
        full_name=full_name,
        location=location or None,
        experience_level=experience_level,  # type: ignore[arg-type]
        links=links[:10],
        education=education[:20],
        experience=experience[:20],
        skills=skills[:50],
        projects=projects[:20],
        certifications=certifications[:20],
        achievements=achievements[:20],
    )
