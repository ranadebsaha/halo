#!/usr/bin/env bash
set -euo pipefail

# Probe submitter: bundles eval_agent.py + the probe runner + probe.jsonl
# (built locally under .pipeline_runs, never committed) and runs stage1-3
# only, one seed, on the hopper image. Cheap memorization check before any
# Stage 1.4 decision.
case "${1:---dry-run}" in
  --dry-run) mode=--dry-run ;;
  --launch) mode=--detach ;;
  *) echo "usage: bash career_agent/evaluation/submit_probe_eval.sh [--dry-run|--launch]" >&2; exit 2 ;;
esac
test "$#" -le 1

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
probe_jsonl="$repo_root/career_agent/.pipeline_runs/evaluation/probe/probe.jsonl"
test -f "$probe_jsonl"

bundle_rel="career_agent/.pipeline_runs/evaluation/probe_$(date +%Y%m%d_%H%M%S)"
bundle="$repo_root/$bundle_rel"
mkdir -p "$bundle"
cp "$repo_root/career_agent/eval_agent.py" "$bundle/"
cp "$repo_root/career_agent/evaluation/run_probe_local.sh" "$bundle/run_probe.sh"
cp "$probe_jsonl" "$bundle/probe.jsonl"

cd "$repo_root"
MSYS2_ARG_CONV_EXCL='*' hf jobs run "$mode" \
  --name career-gemma4-stage1-3-probe \
  --flavor h200 \
  --timeout 60m \
  -v "$bundle_rel:/inputs:ro" \
  -v "hf://buckets/ranadebsaha/career-agent-runs/career-agent-gemma4-stage1-3-merged:/models/stage1-3:ro" \
  -v "hf://buckets/ranadebsaha/career-agent-runs/evaluations/probe-stage1-3:/outputs:rw" \
  public.ecr.aws/whitecircle/halo:hopper-1.3.0 \
  -- bash /inputs/run_probe.sh

if [[ "$mode" == --dry-run ]]; then
  echo "Dry run complete. No paid job was submitted."
else
  echo "Paid H200 probe job submitted."
fi
