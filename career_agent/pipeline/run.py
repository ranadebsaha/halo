"""Safe, resumable entry point for career-agent data-pipeline stages.

Examples (no credentials or network calls):
    python -m career_agent.pipeline.run collect --dry-run
    python -m career_agent.pipeline.run collect --query-file queries.json --dry-run

The live command is intentionally opt-in and records source provenance only.
It does not generate examples, train, upload, publish, or launch a GPU job.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urldefrag, urlparse

import httpx
from dotenv import load_dotenv

from .linkup import SourceRecord, search


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_QUERY_FILE = Path(__file__).with_name("queries.json")
DEFAULT_PROVIDER_ORDER = ["Nebius", "Baseten", "OpenRouter"]
RESUME_TARGETED_TASKS = {
    "resume_diagnostic": 270,
    "resume_portfolio": 120,
    "interview_mock": 60,
    "outreach_template": 30,
    "calendar_event": 45,
    "email_triage": 45,
    "selection_celebration": 30,
}
STAGE1_2_TARGETED_TASKS = {
    "resume_diagnostic": 240,
    "learning_event_roadmap": 80,
    "calendar_event": 20,
    "email_triage": 20,
}
TASK_PROFILES = {
    "stage1-1": RESUME_TARGETED_TASKS,
    "stage1-2": STAGE1_2_TARGETED_TASKS,
}
UNTRUSTED_AGGREGATOR_DOMAINS = {
    "clcoding.com",
    "coursejoiner.com",
    "freshershunt.in",
    "geeksprep.com",
    "jobsnet.in",
    "studentsbizz.com",
}


def is_untrusted_aggregator(url: str) -> bool:
    """Reject repost sites; they often invent or stale-date vacancy details."""

    hostname = (urlparse(url).hostname or "").casefold()
    return any(hostname == domain or hostname.endswith(f".{domain}") for domain in UNTRUSTED_AGGREGATOR_DOMAINS)


def load_queries(path: Path) -> list[str]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, list) or not payload or any(not isinstance(query, str) or not query.strip() for query in payload):
        raise ValueError(f"{path} must be a non-empty JSON array of query strings")
    return [query.strip() for query in payload]


def make_run_dir(output_root: Path, stage: str) -> Path:
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    return output_root / f"{stage}-{stamp}"


def write_manifest(run_dir: Path, queries: list[str], records: list[SourceRecord], dry_run: bool) -> Path:
    run_dir.mkdir(parents=True, exist_ok=False)
    now = datetime.now(UTC).isoformat()
    query_bytes = json.dumps(queries, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    manifest: dict[str, Any] = {
        "schema_version": 1,
        "stage": "collect",
        "created_at": now,
        "mode": "dry-run" if dry_run else "live",
        "provider": "linkup",
        "query_sha256": hashlib.sha256(query_bytes).hexdigest(),
        "queries": queries,
        "record_count": len(records),
        "records": [record.as_dict() for record in records],
        "next_stage": "generate",
        "notes": [
            "Only public-source metadata and snippets are stored.",
            "Before training, validate licensing, freshness, duplicates, and split isolation.",
        ],
    }
    destination = run_dir / "source_manifest.json"
    destination.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return destination


def validate_source_manifest(path: Path) -> tuple[dict[str, Any], list[dict[str, str]], list[dict[str, str]]]:
    """Validate provenance shape and deduplicate records before data generation."""

    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("schema_version") != 1 or payload.get("stage") != "collect":
        raise ValueError(f"{path} is not a schema-version 1 collection manifest")
    source_records = payload.get("records")
    if not isinstance(source_records, list):
        raise ValueError(f"{path} has no records list")
    accepted: list[dict[str, str]] = []
    rejected: list[dict[str, str]] = []
    seen_urls: set[str] = set()
    for index, record in enumerate(source_records):
        if not isinstance(record, dict):
            rejected.append({"index": str(index), "reason": "record is not an object"})
            continue
        url = record.get("url")
        title = record.get("title")
        query = record.get("query")
        snippet = record.get("snippet", "")
        if not all(isinstance(value, str) and value.strip() for value in (url, title, query)):
            rejected.append({"index": str(index), "reason": "url, title, or query is blank"})
            continue
        canonical_url, _ = urldefrag(url.strip())
        if not canonical_url.startswith("https://"):
            rejected.append({"index": str(index), "reason": "source URL must use HTTPS"})
            continue
        if is_untrusted_aggregator(canonical_url):
            rejected.append({"index": str(index), "reason": "untrusted job-board or repost domain"})
            continue
        if canonical_url in seen_urls:
            rejected.append({"index": str(index), "reason": "duplicate URL"})
            continue
        seen_urls.add(canonical_url)
        accepted.append(
            {
                "query": query.strip(),
                "url": canonical_url,
                "title": title.strip(),
                "snippet": snippet.strip() if isinstance(snippet, str) else "",
                "provider": str(record.get("provider", "unknown")),
            }
        )
    return payload, accepted, rejected


def write_validation_manifest(run_dir: Path, source_path: Path, accepted: list[dict[str, str]], rejected: list[dict[str, str]]) -> Path:
    run_dir.mkdir(parents=True, exist_ok=False)
    payload = {
        "schema_version": 1,
        "stage": "validate-sources",
        "created_at": datetime.now(UTC).isoformat(),
        "input_manifest": str(source_path),
        "accepted_count": len(accepted),
        "rejected_count": len(rejected),
        "accepted_records": accepted,
        "rejections": rejected,
        "next_stage": "generate",
        "notes": [
            "This validates collection provenance only; licensing and relevance review remain required.",
            "No provider credentials, network calls, training, upload, or publication occurred.",
        ],
    }
    destination = run_dir / "validation_manifest.json"
    destination.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return destination


def plan_rows(total_rows: int, evaluation_fraction: float, profile: str = "stage1-1") -> dict[str, Any]:
    """Make the targeted next-batch plan explicit before any provider is called."""

    task_profile = TASK_PROFILES[profile]
    if total_rows != sum(task_profile.values()):
        # The fixed distribution is scaled deterministically for caller-selected sizes.
        weights = {name: count / sum(task_profile.values()) for name, count in task_profile.items()}
        allocated = {name: int(total_rows * weight) for name, weight in weights.items()}
        for name in sorted(weights, key=weights.get, reverse=True)[: total_rows - sum(allocated.values())]:
            allocated[name] += 1
    else:
        allocated = dict(task_profile)
    evaluation_rows = round(total_rows * evaluation_fraction)
    return {
        "total_rows": total_rows,
        "train_rows": total_rows - evaluation_rows,
        "evaluation_rows": evaluation_rows,
        "evaluation_fraction": evaluation_fraction,
        "profile": profile,
        "task_allocation": allocated,
        "provider_order": DEFAULT_PROVIDER_ORDER,
        "reserved_providers": ["Mistral", "OpenAI"],
        "quality_gates": [
            "source provenance and licensing review",
            "schema and task-format validation",
            "citation grounding",
            "train/evaluation URL-title isolation",
            "near-duplicate contamination check",
            "held-out resume-diagnostic rubric evaluation",
        ],
        "launch_policy": "No Hugging Face training or GRPO job is launched by this command.",
    }


def task_schedules(
    total_rows: int, evaluation_fraction: float, profile: str = "stage1-1"
) -> tuple[list[str], list[str]]:
    """Deterministically split the targeted task mix into train and held-out eval."""

    allocation = plan_rows(total_rows, evaluation_fraction, profile)["task_allocation"]
    evaluation_rows = round(total_rows * evaluation_fraction)
    ideal = {task: count * evaluation_rows / total_rows for task, count in allocation.items()}
    eval_allocation = {task: int(value) for task, value in ideal.items()}
    remaining = evaluation_rows - sum(eval_allocation.values())
    for task in sorted(allocation, key=lambda task: (ideal[task] - eval_allocation[task], task), reverse=True)[:remaining]:
        eval_allocation[task] += 1
    train_schedule = [task for task, count in allocation.items() for _ in range(count - eval_allocation[task])]
    eval_schedule = [task for task, count in eval_allocation.items() for _ in range(count)]
    return train_schedule, eval_schedule


def load_validation_manifest(path: Path) -> list[dict[str, str]]:
    """Load a completed source-validation artifact, not a raw collection artifact."""

    payload = json.loads(path.read_text(encoding="utf-8"))
    records = payload.get("accepted_records")
    if payload.get("schema_version") != 1 or payload.get("stage") != "validate-sources" or not isinstance(records, list):
        raise ValueError(f"{path} is not a schema-version 1 source-validation manifest")
    if payload.get("accepted_count") != len(records):
        raise ValueError(f"{path} has an inconsistent accepted_count")
    return records


def generate(args: argparse.Namespace) -> Path:
    """Generate a versioned targeted batch; it never uploads or launches training."""

    accepted = load_validation_manifest(args.validated_sources)
    if len(accepted) < 25:
        raise ValueError("generation requires a reviewed validation manifest with at least 25 accepted records")
    output_root = args.output_root or ROOT / ".pipeline_runs"
    run_dir = args.run_dir or make_run_dir(output_root, "generate")
    if run_dir.exists():
        raise FileExistsError(f"Refusing to overwrite existing run directory: {run_dir}")
    train_schedule, eval_schedule = task_schedules(args.new_rows, args.evaluation_fraction, args.profile)
    run_dir.mkdir(parents=True, exist_ok=False)
    train_plan, eval_plan = run_dir / "train_task_plan.json", run_dir / "eval_task_plan.json"
    train_plan.write_text(json.dumps(train_schedule, indent=2) + "\n", encoding="utf-8")
    eval_plan.write_text(json.dumps(eval_schedule, indent=2) + "\n", encoding="utf-8")
    processed_root = run_dir / "processed"
    command = [
        sys.executable,
        str(ROOT / "generate_dataset.py"),
        "--raw-root", str(args.raw_root),
        "--processed-root", str(processed_root),
        "--train-limit", str(len(train_schedule)),
        "--eval-limit", str(len(eval_schedule)),
        "--concurrency", str(args.concurrency),
        "--train-task-plan", str(train_plan),
        "--eval-task-plan", str(eval_plan),
    ]
    if args.include_reserved_providers:
        command.append("--include-reserved-providers")
    subprocess.run(command, check=True)
    subprocess.run([sys.executable, str(ROOT / "check_contamination.py"), "--processed-root", str(processed_root)], check=True)
    manifest = {
        "schema_version": 1,
        "stage": "generate",
        "validated_sources": str(args.validated_sources),
        "accepted_source_count": len(accepted),
        "new_rows": args.new_rows,
        "profile": args.profile,
        "train_rows": len(train_schedule),
        "evaluation_rows": len(eval_schedule),
        "processed_root": str(processed_root),
        "next_stage": "review-and-private-dataset-version",
        "notes": [
            "Provider calls are explicit in this command; no Hugging Face upload or training job is launched.",
            "The generated batch must be reviewed and mixed with the original validated dataset before incremental SFT.",
        ],
    }
    destination = run_dir / "generation_manifest.json"
    destination.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return destination


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        raise FileNotFoundError(f"missing dataset split: {path}")
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("x", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def prepare_dataset(args: argparse.Namespace) -> Path:
    """Merge an audited batch with the original data without touching Hugging Face."""

    base_train, base_eval = read_jsonl(args.base_processed / "train.jsonl"), read_jsonl(args.base_processed / "eval.jsonl")
    new_train, new_eval = read_jsonl(args.new_processed / "train.jsonl"), read_jsonl(args.new_processed / "eval.jsonl")
    run_dir = args.run_dir or make_run_dir(args.output_root or ROOT / ".pipeline_runs", "prepare-dataset")
    if run_dir.exists():
        raise FileExistsError(f"Refusing to overwrite existing run directory: {run_dir}")
    prefix = f"incremental-{Path(args.new_processed).parent.name}"
    renamed_new: list[dict[str, Any]] = []
    for split, rows in (("train", new_train), ("eval", new_eval)):
        for row in rows:
            if not isinstance(row.get("example_id"), str):
                raise ValueError(f"new {split} row has no string example_id")
            renamed_new.append({**row, "example_id": f"{prefix}-{row['example_id']}"})
    combined_train = [*base_train, *renamed_new[: len(new_train)]]
    combined_eval = [*base_eval, *renamed_new[len(new_train) :]]
    ids = [row.get("example_id") for row in [*combined_train, *combined_eval]]
    if len(ids) != len(set(ids)) or any(not isinstance(item, str) for item in ids):
        raise ValueError("combined dataset has duplicate or invalid example_id values")
    dataset_root = run_dir / "dataset"
    dataset_root.mkdir(parents=True, exist_ok=False)
    write_jsonl(dataset_root / "train.jsonl", combined_train)
    write_jsonl(dataset_root / "eval.jsonl", combined_eval)
    subprocess.run([sys.executable, str(ROOT / "check_contamination.py"), "--processed-root", str(dataset_root)], check=True)
    # Keep GRPO prompts in the same immutable dataset revision while ensuring
    # assistant targets never leak into rollout prompts.
    from career_agent.generate_dataset import export_prompt_only_rl_rows

    rl_path = dataset_root / "rl" / "grpo_train.jsonl"
    rl_rows = export_prompt_only_rl_rows(dataset_root / "train.jsonl", rl_path)
    manifest = {
        "schema_version": 1,
        "stage": "prepare-dataset",
        "base_processed": str(args.base_processed),
        "new_processed": str(args.new_processed),
        "dataset_root": str(dataset_root),
        "train_rows": len(combined_train),
        "evaluation_rows": len(combined_eval),
        "grpo_prompt_rows": rl_rows,
        "next_stage": "human-review-then-private-hugging-face-dataset-upload",
        "notes": [
            "No Hugging Face upload, model merge, SFT, GRPO, or publication occurred.",
            "The mixed dataset keeps the original data to reduce forgetting and preserves a held-out evaluation split.",
        ],
    }
    destination = run_dir / "dataset_manifest.json"
    destination.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return destination


def validate_prepared_dataset(
    dataset_root: Path,
    expected_train: int = 960,
    expected_eval: int = 160,
    expected_grpo: int = 960,
) -> dict[str, int]:
    counts = {
        "train_rows": len(read_jsonl(dataset_root / "train.jsonl")),
        "evaluation_rows": len(read_jsonl(dataset_root / "eval.jsonl")),
        "grpo_prompt_rows": len(read_jsonl(dataset_root / "rl" / "grpo_train.jsonl")),
    }
    expected = {
        "train_rows": expected_train,
        "evaluation_rows": expected_eval,
        "grpo_prompt_rows": expected_grpo,
    }
    if counts != expected:
        raise ValueError(f"prepared dataset counts do not match the approved revision: {counts}")
    return counts


def upload_dataset(args: argparse.Namespace) -> Path:
    """Upload one approved dataset folder to an existing private HF branch."""

    if not args.confirm_private_upload:
        raise ValueError("private upload requires --confirm-private-upload")
    counts = validate_prepared_dataset(
        args.dataset_root,
        expected_train=args.expected_train,
        expected_eval=args.expected_eval,
        expected_grpo=args.expected_grpo,
    )
    load_dotenv(ROOT.parent / ".env")
    token = os.getenv("HF_TOKEN")
    if not token:
        raise RuntimeError("HF_TOKEN is required for private dataset upload")
    from huggingface_hub import HfApi

    api = HfApi(token=token)
    info = api.dataset_info(args.repo_id, token=token)
    if not info.private:
        raise RuntimeError(f"refusing upload because {args.repo_id} is not private")
    api.create_branch(repo_id=args.repo_id, branch=args.revision, repo_type="dataset", token=token, exist_ok=True)
    commit = api.upload_folder(
        repo_id=args.repo_id,
        repo_type="dataset",
        revision=args.revision,
        folder_path=args.dataset_root,
        path_in_repo=".",
        token=token,
        commit_message=f"Career-agent incremental dataset {args.revision}",
    )
    run_dir = args.run_dir or make_run_dir(args.output_root or ROOT / ".pipeline_runs", "upload-dataset")
    if run_dir.exists():
        raise FileExistsError(f"Refusing to overwrite existing run directory: {run_dir}")
    run_dir.mkdir(parents=True, exist_ok=False)
    manifest = {
        "schema_version": 1,
        "stage": "upload-dataset",
        "repo_id": args.repo_id,
        "repo_type": "dataset",
        "private": True,
        "revision": args.revision,
        "commit_oid": commit.oid,
        **counts,
        "next_stage": "incremental-sft-job-preparation",
        "notes": ["No model training, GRPO job, public publication, or final submission occurred."],
    }
    destination = run_dir / "upload_manifest.json"
    destination.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return destination


def write_all_dry_run(run_dir: Path, total_rows: int, evaluation_fraction: float, profile: str) -> Path:
    run_dir.mkdir(parents=True, exist_ok=False)
    payload = {
        "schema_version": 1,
        "stage": "all",
        "created_at": datetime.now(UTC).isoformat(),
        "mode": "dry-run",
        "plan": plan_rows(total_rows, evaluation_fraction, profile),
        "stages": ["collect", "validate-sources", "generate", "validate-dataset", "prepare-sft", "evaluate", "prepare-grpo"],
        "notes": [
            "This is a plan only: no credential is read and no provider, upload, or job is called.",
            "Live all-stage execution will be enabled only after each stage has a tested implementation.",
        ],
    }
    destination = run_dir / "pipeline_plan.json"
    destination.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return destination


def collect(args: argparse.Namespace) -> Path:
    queries = load_queries(args.query_file)
    output_root = args.output_root or ROOT / ".pipeline_runs"
    run_dir = args.run_dir or make_run_dir(output_root, "collect")
    if run_dir.exists():
        raise FileExistsError(f"Refusing to overwrite existing run directory: {run_dir}")
    if args.dry_run:
        return write_manifest(run_dir, queries, [], dry_run=True)

    # The program loads local credentials only when a participant explicitly
    # requests a live collection.  They are never serialized or printed.
    load_dotenv(ROOT.parent / ".env")
    api_key = os.getenv("LINKUP_API_KEY")
    if not api_key:
        raise RuntimeError("LINKUP_API_KEY is required for live collection")
    records: list[SourceRecord] = []
    with httpx.Client(timeout=args.timeout) as client:
        for query in queries[: args.max_queries]:
            records.extend(search(client, api_key, query, args.max_results))
    return write_manifest(run_dir, queries[: args.max_queries], records, dry_run=False)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="stage", required=True)
    collection = subparsers.add_parser("collect", help="Collect source provenance through Linkup Search.")
    collection.add_argument("--query-file", type=Path, default=DEFAULT_QUERY_FILE)
    collection.add_argument("--dry-run", action="store_true", help="Write the planned manifest without reading credentials or calling APIs.")
    collection.add_argument("--run-dir", type=Path, help="New directory for this exact run; it must not already exist.")
    collection.add_argument("--output-root", type=Path, help="Defaults to career_agent/.pipeline_runs (Git-ignored).")
    collection.add_argument("--max-queries", type=int, default=3)
    collection.add_argument("--max-results", type=int, default=5)
    collection.add_argument("--timeout", type=float, default=30.0)
    validation = subparsers.add_parser("validate-sources", help="Validate and deduplicate a collection manifest offline.")
    validation.add_argument("--input-manifest", type=Path, required=True)
    validation.add_argument("--run-dir", type=Path, help="New directory for this validation; it must not already exist.")
    validation.add_argument("--output-root", type=Path, help="Defaults to career_agent/.pipeline_runs (Git-ignored).")
    all_stages = subparsers.add_parser("all", help="Plan the full staged pipeline without launching training jobs.")
    all_stages.add_argument("--dry-run", action="store_true", help="Required: produces a plan without reading credentials or calling providers.")
    all_stages.add_argument("--new-rows", type=int, default=600)
    all_stages.add_argument("--evaluation-fraction", type=float, default=0.15)
    all_stages.add_argument("--profile", choices=sorted(TASK_PROFILES), default="stage1-1")
    all_stages.add_argument("--run-dir", type=Path, help="New directory for this plan; it must not already exist.")
    all_stages.add_argument("--output-root", type=Path, help="Defaults to career_agent/.pipeline_runs (Git-ignored).")
    generation = subparsers.add_parser("generate", help="Generate and contamination-check a new targeted batch; no upload or training.")
    generation.add_argument("--validated-sources", type=Path, required=True)
    generation.add_argument("--new-rows", type=int, default=600)
    generation.add_argument("--evaluation-fraction", type=float, default=0.15)
    generation.add_argument("--profile", choices=sorted(TASK_PROFILES), default="stage1-1")
    generation.add_argument("--raw-root", type=Path, default=ROOT / "data" / "raw")
    generation.add_argument("--concurrency", type=int, default=4)
    generation.add_argument("--include-reserved-providers", action="store_true")
    generation.add_argument("--run-dir", type=Path)
    generation.add_argument("--output-root", type=Path)
    preparation = subparsers.add_parser("prepare-dataset", help="Merge original and generated data; contamination-check only.")
    preparation.add_argument("--base-processed", type=Path, default=ROOT / "data" / "processed")
    preparation.add_argument("--new-processed", type=Path, required=True)
    preparation.add_argument("--run-dir", type=Path)
    preparation.add_argument("--output-root", type=Path)
    upload = subparsers.add_parser("upload-dataset", help="Upload an approved revision to an existing private HF dataset repo.")
    upload.add_argument("--dataset-root", type=Path, required=True)
    upload.add_argument("--repo-id", default="ranadebsaha/career-opportunity-agent-data")
    upload.add_argument("--revision", required=True)
    upload.add_argument("--confirm-private-upload", action="store_true")
    upload.add_argument("--expected-train", type=int, default=960)
    upload.add_argument("--expected-eval", type=int, default=160)
    upload.add_argument("--expected-grpo", type=int, default=960)
    upload.add_argument("--run-dir", type=Path)
    upload.add_argument("--output-root", type=Path)
    args = parser.parse_args()
    if args.stage == "collect" and (args.max_queries < 1 or args.max_results < 1 or args.timeout <= 0):
        parser.error("max-queries, max-results, and timeout must be positive")
    if args.stage == "all" and (args.new_rows < 1 or not 0 < args.evaluation_fraction < 1):
        parser.error("new-rows must be positive and evaluation-fraction must be between 0 and 1")
    if args.stage == "generate" and (args.new_rows < 1 or args.concurrency < 1 or not 0 < args.evaluation_fraction < 1):
        parser.error("new-rows and concurrency must be positive and evaluation-fraction must be between 0 and 1")
    return args


def main() -> None:
    args = parse_args()
    if args.stage == "collect":
        manifest = collect(args)
    elif args.stage == "validate-sources":
        _, accepted, rejected = validate_source_manifest(args.input_manifest)
        output_root = args.output_root or ROOT / ".pipeline_runs"
        run_dir = args.run_dir or make_run_dir(output_root, "validate-sources")
        if run_dir.exists():
            raise FileExistsError(f"Refusing to overwrite existing run directory: {run_dir}")
        manifest = write_validation_manifest(run_dir, args.input_manifest, accepted, rejected)
    elif args.stage == "all":
        if not args.dry_run:
            raise ValueError("Only --dry-run is available for all until every live stage is tested independently")
        output_root = args.output_root or ROOT / ".pipeline_runs"
        run_dir = args.run_dir or make_run_dir(output_root, "all")
        if run_dir.exists():
            raise FileExistsError(f"Refusing to overwrite existing run directory: {run_dir}")
        manifest = write_all_dry_run(run_dir, args.new_rows, args.evaluation_fraction, args.profile)
    elif args.stage == "generate":
        manifest = generate(args)
    elif args.stage == "prepare-dataset":
        manifest = prepare_dataset(args)
    elif args.stage == "upload-dataset":
        manifest = upload_dataset(args)
    else:  # Defensive while future stages are added.
        raise ValueError(f"Unsupported stage: {args.stage}")
    print(f"wrote {manifest}")


if __name__ == "__main__":
    main()
