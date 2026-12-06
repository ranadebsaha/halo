"""Private browser UI for testing the career-agent model through an OpenAI-compatible endpoint."""

from __future__ import annotations

import os
from typing import Any

import gradio as gr
import httpx


TASK_INSTRUCTIONS = {
    "Career guidance": "Give practical, evidence-grounded career guidance.",
    "Resume diagnostic": "Review the resume against the target role, identify skill gaps, and ask 3-4 scenario-based diagnostic questions.",
    "Calendar payload": "Return only a JSON object with title, start, end, location, reminder_minutes, url, and notes.",
    "Email triage": "Classify the message as Applied, Shortlisted, Coding Test, Interview Scheduled, Selected/Offer/Winner, or Rejected. Include evidence and a 48-hour preparation checklist when applicable.",
    "Selection posts": "Create clearly distinct LinkedIn and X post drafts without inventing facts.",
}


def endpoint_settings() -> tuple[str, str, str | None]:
    base_url = os.environ.get("MODEL_BASE_URL", "").rstrip("/")
    model = os.environ.get("MODEL_NAME", "career-agent-private")
    api_key = os.environ.get("MODEL_API_KEY")
    if not base_url:
        raise gr.Error("Set MODEL_BASE_URL to a private OpenAI-compatible endpoint before sending a request.")
    return base_url, model, api_key


def generate(task: str, request: str, source_context: str) -> str:
    if not request.strip():
        raise gr.Error("Enter a request.")
    if not source_context.strip():
        raise gr.Error("Provide source context so the agent can ground its response.")

    base_url, model, api_key = endpoint_settings()
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    messages: list[dict[str, str]] = [
        {
            "role": "system",
            "content": (
                "You are a career and opportunity assistant. Use only supplied source context for specific "
                "jobs, events, courses, videos, deadlines, eligibility, or URLs. Do not promise hiring, "
                "selection, admission, salary, visas, or interview outcomes."
            ),
        },
        {"role": "user", "content": f"Task: {task}\n{TASK_INSTRUCTIONS[task]}\n\nSOURCE CONTEXT:\n{source_context}\n\nREQUEST:\n{request}"},
    ]
    payload: dict[str, Any] = {"model": model, "messages": messages, "temperature": 0.2, "max_tokens": 1024}
    try:
        response = httpx.post(f"{base_url}/chat/completions", headers=headers, json=payload, timeout=180.0)
        response.raise_for_status()
        body = response.json()
        return str(body["choices"][0]["message"]["content"]).strip()
    except (httpx.HTTPError, KeyError, TypeError, ValueError) as error:
        raise gr.Error(f"Private model request failed: {error}") from error


with gr.Blocks(title="Career Agent — Private Prototype") as demo:
    gr.Markdown("# Career Agent — Private Prototype\nTest the private model only with supplied source context.")
    task = gr.Dropdown(choices=list(TASK_INSTRUCTIONS), value="Career guidance", label="Task")
    request = gr.Textbox(label="Request", lines=5, placeholder="Paste the user's request, resume, email, or event question.")
    source_context = gr.Textbox(label="Source context", lines=10, placeholder="Paste approved job, course, event, or video source material.")
    submit = gr.Button("Generate", variant="primary")
    answer = gr.Textbox(label="Model response", lines=16)
    submit.click(generate, inputs=[task, request, source_context], outputs=answer)


if __name__ == "__main__":
    demo.launch(server_name="127.0.0.1", server_port=7860)
