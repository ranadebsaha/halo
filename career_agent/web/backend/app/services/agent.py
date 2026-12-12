"""Task instructions and the shared grounding system prompt (carried over from the
Gradio prototype). The model may cite only material in the supplied source context."""

from __future__ import annotations

from ..schemas import Task

SYSTEM_PROMPT = (
    "You are a career and opportunity assistant. Use only supplied source context for specific "
    "jobs, events, courses, videos, deadlines, eligibility, or URLs. Do not promise hiring, "
    "selection, admission, salary, visas, or interview outcomes."
)

STRUCTURED_OUTPUT_NOTE = (
    "Respond with exactly one JSON object and nothing else — no markdown fences, no prose."
)

RESUME_EXTRACTION_SYSTEM = (
    "You are a resume-extraction service. Extract only facts explicitly present in the supplied "
    "resume text into the requested JSON schema. Never invent or infer a missing value — leave it "
    "empty. Preserve exact names, dates, organizations, titles, technologies, and URLs. Put a short "
    "note on any field whose evidence is ambiguous. Every URL must be an https:// URL copied from "
    "the text. Do not include the raw resume text in your reply."
)

TASK_INSTRUCTIONS: dict[Task, str] = {
    Task.GUIDANCE: "Give practical, evidence-grounded career guidance.",
    Task.RESUME: (
        "Review the resume against the target role, identify skill gaps, and ask "
        "3-4 scenario-based diagnostic questions."
    ),
    Task.JOBS: "Match the resume against the supplied job descriptions and list exact skill gaps.",
    Task.CALENDAR: (
        "Return only a JSON object with title, start, end, location, reminder_minutes, url, and notes."
    ),
    Task.MAIL: (
        "Classify the message as Applied, Shortlisted, Coding Test, Interview Scheduled, "
        "Selected/Offer/Winner, or Rejected. Include evidence and a 48-hour preparation "
        "checklist when applicable."
    ),
    Task.POSTS: "Create clearly distinct LinkedIn and X post drafts without inventing facts.",
}
