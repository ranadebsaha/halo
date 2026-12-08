"""Focused tests for the offline collection contract."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from career_agent.pipeline.linkup import normalize_search_results
from career_agent.pipeline.preflight import run_preflight
from career_agent.pipeline.run import load_queries, load_validation_manifest, plan_rows, prepare_dataset, task_schedules, validate_prepared_dataset, validate_source_manifest, write_manifest


class PipelineTests(unittest.TestCase):
    def test_normalize_deduplicates_and_uses_supported_fields(self) -> None:
        records = normalize_search_results(
            "query",
            {
                "results": [
                    {"url": "https://example.com/a", "title": "A", "description": "first"},
                    {"url": "https://example.com/a", "title": "duplicate"},
                    {"url": "not-a-url", "title": "ignored"},
                ]
            },
        )
        self.assertEqual([record.as_dict() for record in records], [{"query": "query", "url": "https://example.com/a", "title": "A", "snippet": "first", "provider": "linkup"}])

    def test_load_queries_rejects_invalid_shape(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "queries.json"
            path.write_text(json.dumps({"query": "no"}), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_queries(path)

    def test_dry_manifest_contains_no_credentials_or_records(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            run_dir = Path(directory) / "run"
            path = write_manifest(run_dir, ["test query"], [], dry_run=True)
            payload = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(payload["mode"], "dry-run")
            self.assertEqual(payload["record_count"], 0)
            self.assertNotIn("api_key", json.dumps(payload).casefold())

    def test_validation_deduplicates_fragments_and_rejects_non_https(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source_manifest.json"
            path.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "stage": "collect",
                        "records": [
                            {"query": "q", "url": "https://example.com/a#part", "title": "A", "snippet": "one"},
                            {"query": "q", "url": "https://example.com/a", "title": "again", "snippet": "two"},
                            {"query": "q", "url": "http://example.com/b", "title": "B", "snippet": "three"},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            _, accepted, rejected = validate_source_manifest(path)
            self.assertEqual(accepted[0]["url"], "https://example.com/a")
            self.assertEqual(len(accepted), 1)
            self.assertEqual(len(rejected), 2)

    def test_validation_rejects_known_job_aggregator(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source_manifest.json"
            path.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "stage": "collect",
                        "records": [
                            {"query": "q", "url": "https://jobsnet.in/example", "title": "Repost"},
                            {"query": "q", "url": "https://careers.example.edu/role", "title": "Official"},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            _, accepted, rejected = validate_source_manifest(path)
        self.assertEqual(len(accepted), 1)
        self.assertEqual(rejected[0]["reason"], "untrusted job-board or repost domain")

    def test_six_hundred_row_plan_has_targeted_split(self) -> None:
        plan = plan_rows(600, 0.15)
        self.assertEqual((plan["train_rows"], plan["evaluation_rows"]), (510, 90))
        self.assertEqual(sum(plan["task_allocation"].values()), 600)
        self.assertGreater(plan["task_allocation"]["resume_diagnostic"], plan["task_allocation"]["calendar_event"])

    def test_preflight_rejects_unbalanced_or_missing_corpus(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            report = run_preflight(None, None, Path(directory))
        self.assertFalse(report["ready_for_live_generation"])
        self.assertIn("balanced raw corpus is not present yet", report["checks"]["balanced_raw_corpus"]["failures"][0])

    def test_task_schedules_preserve_six_hundred_row_allocation(self) -> None:
        train, evaluation = task_schedules(600, 0.15)
        self.assertEqual((len(train), len(evaluation)), (510, 90))
        self.assertEqual(train.count("resume_diagnostic") + evaluation.count("resume_diagnostic"), 270)

    def test_stage1_2_plan_targets_measured_gaps_and_keeps_eval_held_out(self) -> None:
        plan = plan_rows(360, 0.15, profile="stage1-2")
        self.assertEqual((plan["train_rows"], plan["evaluation_rows"]), (306, 54))
        self.assertEqual(
            plan["task_allocation"],
            {
                "resume_diagnostic": 240,
                "learning_event_roadmap": 80,
                "calendar_event": 20,
                "email_triage": 20,
            },
        )
        train, evaluation = task_schedules(360, 0.15, profile="stage1-2")
        self.assertEqual((len(train), len(evaluation)), (306, 54))
        self.assertEqual(evaluation.count("resume_diagnostic"), 36)
        self.assertEqual(evaluation.count("learning_event_roadmap"), 12)

    def test_upload_validation_accepts_explicit_stage1_2_counts(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "rl").mkdir()
            files_and_counts = (
                (root / "train.jsonl", 3),
                (root / "eval.jsonl", 2),
                (root / "rl" / "grpo_train.jsonl", 3),
            )
            for path, count in files_and_counts:
                path.write_text(
                    "".join(json.dumps({"example_id": f"row-{index}"}) + "\n" for index in range(count)),
                    encoding="utf-8",
                )
            counts = validate_prepared_dataset(root, expected_train=3, expected_eval=2, expected_grpo=3)
            self.assertEqual(counts["train_rows"], 3)

    def test_load_validation_manifest_accepts_its_own_artifact_shape(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "validation_manifest.json"
            path.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "stage": "validate-sources",
                        "accepted_count": 1,
                        "accepted_records": [{"url": "https://example.edu/source"}],
                    }
                ),
                encoding="utf-8",
            )
            self.assertEqual(len(load_validation_manifest(path)), 1)

    def test_prepare_dataset_renames_new_ids_before_merging(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            base, new = root / "base", root / "new"
            base.mkdir()
            new.mkdir()
            row = {
                "example_id": "train-000001",
                "task_type": "resume_diagnostic",
                "messages": [{"role": "user", "content": "question"}, {"role": "assistant", "content": "answer"}],
            }
            for folder in (base, new):
                (folder / "train.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")
                (folder / "eval.jsonl").write_text(json.dumps({**row, "example_id": "eval-000001"}) + "\n", encoding="utf-8")
            with patch("career_agent.pipeline.run.subprocess.run"):
                manifest = prepare_dataset(type("Args", (), {"base_processed": base, "new_processed": new, "run_dir": root / "output", "output_root": None})())
            payload = json.loads(manifest.read_text(encoding="utf-8"))
            self.assertEqual((payload["train_rows"], payload["evaluation_rows"]), (2, 2))
            self.assertEqual(payload["grpo_prompt_rows"], 2)

    def test_upload_validation_requires_approved_split_counts(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "rl").mkdir()
            for path in (root / "train.jsonl", root / "eval.jsonl", root / "rl" / "grpo_train.jsonl"):
                path.write_text(json.dumps({"example_id": "one"}) + "\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                validate_prepared_dataset(root)


if __name__ == "__main__":
    unittest.main()
