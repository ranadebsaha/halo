"""Reject cross-split near duplicates and citations not present in their prompt context."""
import json
import re
import argparse
from pathlib import Path

from rapidfuzz.fuzz import ratio

ROOT = Path(__file__).resolve().parent
URL = re.compile(r"https?://[^\s)\]}>\"']+")
VIDEO_INDEX = re.compile(r"\bvideo\s*(?:#|index\s*)?(\d+)\b", re.IGNORECASE)
CALENDAR_KEYS = {"title", "start", "end", "location", "reminder_minutes", "url", "notes"}
TRIAGE_KEYS = {"status", "evidence", "prep_48_hours", "learning_urls"}
TRIAGE_STATUSES = {"Applied", "Shortlisted", "Coding Test", "Interview Scheduled", "Rejected"}
SOURCE_MARKER = "\n\nSOURCE CONTEXT (use only this evidence):\n"


def rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def text(row: dict) -> str:
    return " ".join(message["content"] for message in row["messages"])


def urls(text: str) -> set[str]:
    return {url.rstrip(".,;:!?") for url in URL.findall(text)}


def context_payload(row: dict) -> dict:
    first_user = next(message["content"] for message in row["messages"] if message["role"] == "user")
    if SOURCE_MARKER not in first_user:
        raise ValueError(f"{row.get('example_id')} has no source context marker")
    return json.loads(first_user.split(SOURCE_MARKER, 1)[1])


def source_keys(row: dict) -> tuple[set[str], set[str]]:
    source_urls, source_titles = set(), set()
    for records in context_payload(row).values():
        for record in records:
            if record.get("url"):
                source_urls.add(record["url"].casefold())
            if record.get("title"):
                source_titles.add(record["title"].casefold())
            for video in record.get("videos", []):
                if video.get("url"):
                    source_urls.add(video["url"].casefold())
                if video.get("title"):
                    source_titles.add(video["title"].casefold())
    return source_urls, source_titles


def validate_citations(row: dict) -> None:
    assistant = "\n".join(message["content"] for message in row["messages"] if message["role"] == "assistant")
    context = json.dumps(context_payload(row), ensure_ascii=False)
    unknown = urls(assistant) - urls(context)
    if unknown:
        raise ValueError(f"ungrounded URLs: {sorted(unknown)}")
    allowed_indices = set(re.findall(r'"video_index"\s*:\s*(\d+)', context))
    cited_indices = set(VIDEO_INDEX.findall(assistant))
    if cited_indices - allowed_indices:
        raise ValueError(f"ungrounded video indices: {sorted(cited_indices - allowed_indices)}")
    if row.get("task_type") == "learning_event_roadmap" and len(cited_indices) < 2:
        raise ValueError("learning roadmap cites fewer than two video indices")


def validate_task(row: dict) -> None:
    task_type = row.get("task_type")
    messages = row.get("messages", [])
    roles = [message.get("role") for message in messages]
    expected = ["user", "assistant", "user", "assistant"] if task_type == "resume_diagnostic" else ["user", "assistant"]
    if roles != expected:
        raise ValueError(f"{row.get('example_id')} has invalid roles for {task_type}: {roles}")
    assistant = messages[-1]["content"]
    if task_type == "resume_diagnostic" and messages[1]["content"].count("?") not in (3, 4):
        raise ValueError("resume diagnostic does not contain 3 or 4 questions")
    if task_type == "calendar_event":
        payload = json.loads(assistant)
        if not isinstance(payload, dict) or set(payload) != CALENDAR_KEYS:
            raise ValueError("calendar payload has invalid keys")
        if not isinstance(payload["reminder_minutes"], int):
            raise ValueError("calendar reminder_minutes is not an integer")
        if payload["url"] not in urls(messages[0]["content"]):
            raise ValueError("calendar URL is not grounded in context")
    if task_type == "email_triage":
        payload = json.loads(assistant)
        if not isinstance(payload, dict) or set(payload) != TRIAGE_KEYS:
            raise ValueError("email triage payload has invalid keys")
        if payload["status"] not in TRIAGE_STATUSES:
            raise ValueError(f"invalid email status: {payload['status']}")
        if not isinstance(payload["prep_48_hours"], list) or not isinstance(payload["learning_urls"], list):
            raise ValueError("email triage lists have invalid types")
        if payload["status"] in {"Shortlisted", "Coding Test", "Interview Scheduled"} and not payload["prep_48_hours"]:
            raise ValueError("actionable email status has no 48-hour checklist")
    if task_type == "selection_celebration":
        lowered = assistant.casefold()
        if "linkedin" not in lowered or not re.search(r"\bx\s*(?:\(|:|post)", lowered):
            raise ValueError("selection response lacks distinct LinkedIn and X drafts")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--processed-root", type=Path, default=ROOT / "data" / "processed")
    args = parser.parse_args()
    train, evaluation = rows(args.processed_root / "train.jsonl"), rows(args.processed_root / "eval.jsonl")
    for row in train + evaluation:
        validate_task(row)
        validate_citations(row)
    train_urls, train_titles = set(), set()
    eval_urls, eval_titles = set(), set()
    for row in train:
        row_urls, row_titles = source_keys(row)
        train_urls.update(row_urls)
        train_titles.update(row_titles)
    for row in evaluation:
        row_urls, row_titles = source_keys(row)
        eval_urls.update(row_urls)
        eval_titles.update(row_titles)
    if train_urls & eval_urls or train_titles & eval_titles:
        raise ValueError("train/eval source URL or title overlap")
    for left in train:
        for right in evaluation:
            if ratio(text(left), text(right)) >= 90:
                raise ValueError("near-duplicate train/eval conversation")
    print(f"passed: {len(train)} train and {len(evaluation)} eval rows; no citation or near-duplicate contamination")


if __name__ == "__main__":
    main()
