"""Offline gates for the next career-agent data and incremental-SFT run."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
PIPELINE_ROOT = Path(__file__).resolve().parent
INCREMENTAL_SFT_CONFIG = PIPELINE_ROOT / "configs" / "sft_gemma4_incremental.yaml"
GRPO_CONFIG = ROOT / "configs" / "grpo_gemma4.yaml"
REQUIRED_RAW_CATEGORIES = {"job", "event", "youtube_playlist", "nptel", "dsa_prep"}
REQUIRED_INCREMENTAL_MARKERS = {
    "resume_from_checkpoint: null",
    "model_name_or_path: /tmp/career-agent-gemma4-stage1-merged",
    "dataset: /tmp/career-agent-sft-dataset",
    "report_to: none",
}


def load_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"{path} must hold a JSON object")
    return payload


def check_incremental_recipe(path: Path) -> list[str]:
    if not path.is_file():
        return [f"missing incremental SFT recipe: {path}"]
    text = path.read_text(encoding="utf-8")
    failures = [f"incremental SFT recipe missing `{marker}`" for marker in REQUIRED_INCREMENTAL_MARKERS if marker not in text]
    if "resume_from_checkpoint: true" in text:
        failures.append("incremental SFT recipe must not restore an old trainer state")
    active_model_path = next((line.strip() for line in text.splitlines() if line.startswith("model_name_or_path:")), "")
    if "checkpoint-72" in active_model_path:
        failures.append("incremental SFT recipe must not use checkpoint-72 as a model revision/path")
    return failures


def check_grpo_recipe(path: Path) -> list[str]:
    if not path.is_file():
        return [f"missing GRPO recipe: {path}"]
    text = path.read_text(encoding="utf-8")
    required = ("resume_from_checkpoint: null", "use_vllm: true", "vllm_server_host: 127.0.0.1", "policies:", "checklist:")
    return [f"GRPO recipe missing `{marker}`" for marker in required if marker not in text]


def check_dataset_contract(raw_root: Path) -> list[str]:
    """Check names and category balance without reading personal resume data."""

    train_path, eval_path = raw_root / "train_corpus.json", raw_root / "eval_corpus.json"
    if not train_path.is_file() or not eval_path.is_file():
        return ["balanced raw corpus is not present yet (requires train_corpus.json and eval_corpus.json)"]
    failures: list[str] = []
    for path in (train_path, eval_path):
        rows = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(rows, list):
            failures.append(f"{path.name} is not a JSON list")
            continue
        categories = {row.get("category") for row in rows if isinstance(row, dict)}
        missing = REQUIRED_RAW_CATEGORIES - categories
        if missing:
            failures.append(f"{path.name} missing categories: {', '.join(sorted(missing))}")
    return failures


def check_plan(path: Path | None) -> list[str]:
    if path is None:
        return []
    payload = load_json(path)
    plan = payload.get("plan")
    if payload.get("stage") != "all" or not isinstance(plan, dict):
        return ["pipeline plan is not an `all` manifest"]
    expected = {"total_rows": 600, "train_rows": 510, "evaluation_rows": 90}
    return [f"pipeline plan has {key}={plan.get(key)!r}; expected {value}" for key, value in expected.items() if plan.get(key) != value]


def check_validated_sources(path: Path | None) -> list[str]:
    if path is None:
        return []
    payload = load_json(path)
    if payload.get("stage") != "validate-sources":
        return ["source validation input is not a validate-sources manifest"]
    accepted = payload.get("accepted_count")
    if not isinstance(accepted, int) or accepted < 25:
        return [f"source validation has {accepted!r} accepted records; need at least 25 before a 600-row generation run"]
    return []


def run_preflight(plan: Path | None, validated_sources: Path | None, raw_root: Path) -> dict[str, Any]:
    checks = {
        "incremental_sft_recipe": check_incremental_recipe(INCREMENTAL_SFT_CONFIG),
        "grpo_recipe": check_grpo_recipe(GRPO_CONFIG),
        "pipeline_plan": check_plan(plan),
        "validated_sources": check_validated_sources(validated_sources),
        "balanced_raw_corpus": check_dataset_contract(raw_root),
    }
    failures = [failure for group in checks.values() for failure in group]
    return {
        "schema_version": 1,
        "stage": "preflight",
        "ready_for_live_generation": not failures,
        "checks": {name: {"passed": not group, "failures": group} for name, group in checks.items()},
        "next_action": "live pipeline may proceed" if not failures else "fix every failed gate; do not run provider generation or training yet",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, help="Optional `all --dry-run` manifest; checks the 600/510/90 contract.")
    parser.add_argument("--validated-sources", type=Path, help="Optional validation manifest; requires at least 25 accepted sources.")
    parser.add_argument("--raw-root", type=Path, default=ROOT / "data" / "raw")
    parser.add_argument("--output", type=Path, help="Optional new JSON report path.")
    parser.add_argument("--require-ready", action="store_true", help="Exit non-zero when any safety gate is incomplete.")
    args = parser.parse_args()
    report = run_preflight(args.plan, args.validated_sources, args.raw_root)
    rendered = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        if args.output.exists():
            raise FileExistsError(f"Refusing to overwrite preflight report: {args.output}")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
        print(f"wrote {args.output}")
    else:
        print(rendered, end="")
    if args.require_ready and not report["ready_for_live_generation"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
