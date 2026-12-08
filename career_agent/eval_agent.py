"""Evaluate career-agent checkpoints with deterministic grounding and format metrics.

Local example:
    python career_agent/eval_agent.py --backend local --model google/gemma-4-26B-A4B

Adapter example:
    python career_agent/eval_agent.py --backend local --model google/gemma-4-26B-A4B \
        --adapter checkpoints/career-agent-gemma4-lora/checkpoint-100

OpenAI-compatible example (including a local vLLM server):
    python career_agent/eval_agent.py --backend openai --model served-model \
        --base-url http://localhost:8000/v1

Direct vLLM model-path example (run in Halo's vLLM image):
    python career_agent/eval_agent.py --backend vllm --model /models/gemma4 \
        --tensor-parallel-size 4
"""

import argparse
import importlib
import json
import os
import re
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

import httpx

SOURCE_MARKER = "\n\nSOURCE CONTEXT (use only this evidence):\n"
URL_PATTERN = re.compile(r"https?://[^\s)\]}>\"']+")
VIDEO_INDEX = re.compile(r"\bvideo\s*(?:#|index\s*)?(\d+)\b", re.IGNORECASE)
NUMBERED_QUESTION = re.compile(r"(?m)^\s*(\d+)[.)]\s+.+\?\s*$")
CALENDAR_KEYS = {"title", "start", "end", "location", "reminder_minutes", "url", "notes"}
TRIAGE_KEYS = {"status", "evidence", "prep_48_hours", "learning_urls"}
TRIAGE_STATUSES = {"Applied", "Shortlisted", "Coding Test", "Interview Scheduled", "Rejected"}
TASK_METRICS = (
    "resume_diagnostic_accuracy",
    "calendar_schema_accuracy",
    "email_triage_schema_accuracy",
    "selection_draft_separation_accuracy",
)


class GenerationBackend(Protocol):
    def generate(self, messages: list[dict[str, str]], seed: int, max_new_tokens: int) -> str: ...

    def generate_batch(
        self, conversations: list[list[dict[str, str]]], seed: int, max_new_tokens: int
    ) -> list[str]: ...


def format_generation_prompt(tokenizer: Any, messages: list[dict[str, str]], model_name: str) -> str:
    """Format a conversation even when a base checkpoint has no chat template."""
    if getattr(tokenizer, "chat_template", None):
        return tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)

    if "gemma" in model_name.casefold():
        turns = [
            f"<start_of_turn>{message['role']}\n{message['content']}<end_of_turn>"
            for message in messages
        ]
        return "\n".join([*turns, "<start_of_turn>model\n"])

    turns = [f"{message['role'].title()}: {message['content']}" for message in messages]
    return "\n\n".join([*turns, "Assistant:"])


@dataclass
class LocalBackend:
    model_name_or_path: str
    adapter_path: str | None
    tokenizer_name_or_path: str | None
    dtype_name: str
    max_input_tokens: int
    trust_remote_code: bool

    def __post_init__(self) -> None:
        self.torch = importlib.import_module("torch")
        transformers = importlib.import_module("transformers")
        dtype = "auto" if self.dtype_name == "auto" else getattr(self.torch, self.dtype_name)
        tokenizer_source = self.tokenizer_name_or_path or self.model_name_or_path
        self.tokenizer = transformers.AutoTokenizer.from_pretrained(
            tokenizer_source,
            trust_remote_code=self.trust_remote_code,
        )
        self.model = transformers.AutoModelForCausalLM.from_pretrained(
            self.model_name_or_path,
            torch_dtype=dtype,
            device_map="auto",
            attn_implementation="sdpa",
            trust_remote_code=self.trust_remote_code,
        )
        if self.adapter_path:
            peft = importlib.import_module("peft")
            self.model = peft.PeftModel.from_pretrained(self.model, self.adapter_path)
        self.tokenizer.padding_side = "left"
        if self.tokenizer.pad_token_id is None:
            if self.tokenizer.eos_token_id is None:
                raise ValueError("tokenizer needs a pad_token_id or eos_token_id for batched generation")
            self.tokenizer.pad_token = self.tokenizer.eos_token
        self.model.eval()

    def generate(self, messages: list[dict[str, str]], seed: int, max_new_tokens: int) -> str:
        return self.generate_batch([messages], seed, max_new_tokens)[0]

    def generate_batch(
        self, conversations: list[list[dict[str, str]]], seed: int, max_new_tokens: int
    ) -> list[str]:
        self.torch.manual_seed(seed)
        if self.torch.cuda.is_available():
            self.torch.cuda.manual_seed_all(seed)
        prompts = [
            format_generation_prompt(self.tokenizer, messages, self.model_name_or_path)
            for messages in conversations
        ]
        encoded = self.tokenizer(
            prompts,
            padding=True,
            return_tensors="pt",
            return_dict=True,
            truncation=True,
            max_length=self.max_input_tokens,
        )
        model_device = next(self.model.parameters()).device
        inputs = {name: value.to(model_device) for name, value in encoded.items()}
        with self.torch.inference_mode():
            generated = self.model.generate(
                **inputs,
                max_new_tokens=max_new_tokens,
                do_sample=False,
                pad_token_id=self.tokenizer.pad_token_id,
            )
        prompt_length = inputs["input_ids"].shape[1]
        return [
            self.tokenizer.decode(sequence[prompt_length:], skip_special_tokens=True).strip()
            for sequence in generated
        ]


@dataclass
class OpenAIBackend:
    model: str
    base_url: str
    api_key_env: str
    timeout: float

    def __post_init__(self) -> None:
        self.client = httpx.Client(timeout=self.timeout)

    def generate(self, messages: list[dict[str, str]], seed: int, max_new_tokens: int) -> str:
        headers = {"Content-Type": "application/json"}
        api_key = os.getenv(self.api_key_env)
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        response = self.client.post(
            self.base_url.rstrip("/") + "/chat/completions",
            headers=headers,
            json={
                "model": self.model,
                "messages": messages,
                "temperature": 0,
                "seed": seed,
                "max_tokens": max_new_tokens,
            },
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"].strip()

    def generate_batch(
        self, conversations: list[list[dict[str, str]]], seed: int, max_new_tokens: int
    ) -> list[str]:
        return [self.generate(messages, seed, max_new_tokens) for messages in conversations]


@dataclass
class VllmBackend:
    model_name_or_path: str
    adapter_path: str | None
    tokenizer_name_or_path: str | None
    dtype_name: str
    tensor_parallel_size: int
    max_model_len: int
    max_lora_rank: int
    trust_remote_code: bool

    def __post_init__(self) -> None:
        vllm = importlib.import_module("vllm")
        self.sampling_params_type = vllm.SamplingParams
        self.llm = vllm.LLM(
            model=self.model_name_or_path,
            tokenizer=self.tokenizer_name_or_path or self.model_name_or_path,
            dtype=self.dtype_name,
            tensor_parallel_size=self.tensor_parallel_size,
            max_model_len=self.max_model_len,
            max_lora_rank=self.max_lora_rank,
            trust_remote_code=self.trust_remote_code,
            enable_lora=bool(self.adapter_path),
        )
        self.tokenizer = self.llm.get_tokenizer()
        self.lora_request = None
        if self.adapter_path:
            request_module = importlib.import_module("vllm.lora.request")
            self.lora_request = request_module.LoRARequest("career-agent", 1, self.adapter_path)

    def generate(self, messages: list[dict[str, str]], seed: int, max_new_tokens: int) -> str:
        return self.generate_batch([messages], seed, max_new_tokens)[0]

    def generate_batch(
        self, conversations: list[list[dict[str, str]]], seed: int, max_new_tokens: int
    ) -> list[str]:
        prompts = [
            format_generation_prompt(self.tokenizer, messages, self.model_name_or_path)
            for messages in conversations
        ]
        sampling_params = self.sampling_params_type(
            temperature=0,
            seed=seed,
            max_tokens=max_new_tokens,
        )
        result = self.llm.generate(
            prompts,
            sampling_params,
            lora_request=self.lora_request,
            use_tqdm=False,
        )
        return [item.outputs[0].text.strip() for item in result]


def urls(text: str) -> set[str]:
    return {url.rstrip(".,;:!?") for url in URL_PATTERN.findall(text)}


def load_rows(path: Path, limit: int | None) -> list[dict[str, Any]]:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if limit is not None:
        rows = rows[:limit]
    if not rows:
        raise ValueError(f"{path} contains no evaluation rows")
    return rows


def source_context(row: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    first_user = next(message["content"] for message in row["messages"] if message["role"] == "user")
    if SOURCE_MARKER not in first_user:
        raise ValueError(f"{row.get('example_id')} has no source context marker")
    return json.loads(first_user.split(SOURCE_MARKER, 1)[1])


def allowed_video_indices(context: dict[str, list[dict[str, Any]]]) -> set[str]:
    return {
        str(video["video_index"])
        for records in context.values()
        for record in records
        for video in record.get("videos", [])
        if "video_index" in video
    }


def predict_conversations(
    backend: GenerationBackend,
    rows: list[dict[str, Any]],
    seed: int,
    max_new_tokens: int,
) -> list[list[dict[str, str]]]:
    predictions: list[list[dict[str, str]]] = []
    for row in rows:
        reference = row["messages"]
        first_user = {"role": "user", "content": reference[0]["content"]}
        predictions.append([first_user])
        if row.get("task_type") == "resume_diagnostic":
            if len(reference) != 4 or reference[2].get("role") != "user":
                raise ValueError("resume_diagnostic reference must contain four alternating messages")

    first_responses = backend.generate_batch(predictions, seed, max_new_tokens)
    for prediction, response in zip(predictions, first_responses, strict=True):
        prediction.append({"role": "assistant", "content": response})

    diagnostic_indices = [index for index, row in enumerate(rows) if row.get("task_type") == "resume_diagnostic"]
    if diagnostic_indices:
        follow_up_conversations = []
        for index in diagnostic_indices:
            follow_up = {"role": "user", "content": rows[index]["messages"][2]["content"]}
            predictions[index].append(follow_up)
            follow_up_conversations.append(predictions[index])
        final_responses = backend.generate_batch(follow_up_conversations, seed, max_new_tokens)
        for index, response in zip(diagnostic_indices, final_responses, strict=True):
            predictions[index].append({"role": "assistant", "content": response})

    return predictions


def strict_json(text: str) -> dict[str, Any] | None:
    try:
        payload = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return None
    return payload if isinstance(payload, dict) else None


def score_prediction(row: dict[str, Any], prediction: list[dict[str, str]]) -> dict[str, Any]:
    task_type = row.get("task_type")
    context = source_context(row)
    context_text = json.dumps(context, ensure_ascii=False)
    assistant_messages = [message["content"] for message in prediction if message["role"] == "assistant"]
    assistant_text = "\n".join(assistant_messages)

    cited_urls = urls(assistant_text)
    context_urls = urls(context_text)
    unknown_urls = cited_urls - context_urls
    cited_indices = set(VIDEO_INDEX.findall(assistant_text))
    grounded_indices = allowed_video_indices(context)
    unknown_indices = cited_indices - grounded_indices
    video_row_valid = not unknown_indices and (task_type != "learning_event_roadmap" or len(cited_indices) >= 2)

    metrics: dict[str, bool | None] = {metric: None for metric in TASK_METRICS}
    metrics["url_grounding_row_accuracy"] = not unknown_urls
    metrics["video_index_row_accuracy"] = video_row_valid

    if task_type == "resume_diagnostic":
        questions = NUMBERED_QUESTION.findall(assistant_messages[0]) if assistant_messages else []
        metrics["resume_diagnostic_accuracy"] = (
            [message["role"] for message in prediction] == ["user", "assistant", "user", "assistant"]
            and len(questions) in (3, 4)
            and questions == [str(number) for number in range(1, len(questions) + 1)]
            and assistant_messages[0].count("?") == len(questions)
        )
    elif task_type == "calendar_event":
        payload = strict_json(assistant_messages[-1]) if assistant_messages else None
        metrics["calendar_schema_accuracy"] = bool(
            payload is not None
            and set(payload) == CALENDAR_KEYS
            and isinstance(payload["reminder_minutes"], int)
            and payload["url"] in context_urls
        )
    elif task_type == "email_triage":
        payload = strict_json(assistant_messages[-1]) if assistant_messages else None
        metrics["email_triage_schema_accuracy"] = bool(
            payload is not None
            and set(payload) == TRIAGE_KEYS
            and payload["status"] in TRIAGE_STATUSES
            and isinstance(payload["prep_48_hours"], list)
            and isinstance(payload["learning_urls"], list)
            and (
                payload["status"] not in {"Shortlisted", "Coding Test", "Interview Scheduled"}
                or bool(payload["prep_48_hours"])
            )
        )
    elif task_type == "selection_celebration":
        lowered = assistant_messages[-1].casefold() if assistant_messages else ""
        metrics["selection_draft_separation_accuracy"] = bool(
            "linkedin" in lowered and re.search(r"\bx\s*(?:\(|:|post)", lowered)
        )

    return {
        "example_id": row.get("example_id"),
        "task_type": task_type,
        "metrics": metrics,
        "cited_url_count": len(cited_urls),
        "unknown_url_count": len(unknown_urls),
        "cited_video_index_count": len(cited_indices),
        "unknown_video_index_count": len(unknown_indices),
        "responses": assistant_messages,
        "error": None,
    }


def failed_result(row: dict[str, Any], error: Exception) -> dict[str, Any]:
    metrics: dict[str, bool | None] = {metric: None for metric in TASK_METRICS}
    metrics["url_grounding_row_accuracy"] = False
    metrics["video_index_row_accuracy"] = False
    task_metric = {
        "resume_diagnostic": "resume_diagnostic_accuracy",
        "calendar_event": "calendar_schema_accuracy",
        "email_triage": "email_triage_schema_accuracy",
        "selection_celebration": "selection_draft_separation_accuracy",
    }.get(row.get("task_type"))
    if task_metric:
        metrics[task_metric] = False
    return {
        "example_id": row.get("example_id"),
        "task_type": row.get("task_type"),
        "metrics": metrics,
        "cited_url_count": 0,
        "unknown_url_count": 0,
        "cited_video_index_count": 0,
        "unknown_video_index_count": 0,
        "responses": [],
        "error": f"{type(error).__name__}: {error}",
    }


def evaluate_seed(
    backend: GenerationBackend,
    rows: list[dict[str, Any]],
    seed: int,
    max_new_tokens: int,
    batch_size: int,
) -> list[dict[str, Any]]:
    results = []
    for start in range(0, len(rows), batch_size):
        batch = rows[start : start + batch_size]
        try:
            predictions = predict_conversations(backend, batch, seed, max_new_tokens)
        except Exception as error:  # One failed request must not erase the completed evaluation rows.
            results.extend(failed_result(row, error) for row in batch)
            continue
        for row, prediction in zip(batch, predictions, strict=True):
            try:
                results.append(score_prediction(row, prediction))
            except Exception as error:  # A scoring error must not erase the completed evaluation rows.
                results.append(failed_result(row, error))
    return results


def mean_boolean(results: list[dict[str, Any]], metric: str) -> float | None:
    values = [result["metrics"][metric] for result in results if result["metrics"].get(metric) is not None]
    return sum(values) / len(values) if values else None


def summarize(results: list[dict[str, Any]]) -> dict[str, float | int | None]:
    cited_urls = sum(result["cited_url_count"] for result in results)
    unknown_urls = sum(result["unknown_url_count"] for result in results)
    cited_indices = sum(result["cited_video_index_count"] for result in results)
    unknown_indices = sum(result["unknown_video_index_count"] for result in results)
    return {
        "evaluated_rows": len(results),
        "failed_rows": sum(result["error"] is not None for result in results),
        "url_citation_grounding_rate": 1 - unknown_urls / cited_urls if cited_urls else 1.0,
        "url_hallucination_rate": unknown_urls / cited_urls if cited_urls else 0.0,
        "url_grounding_row_accuracy": mean_boolean(results, "url_grounding_row_accuracy"),
        "video_index_grounding_accuracy": 1 - unknown_indices / cited_indices if cited_indices else 1.0,
        "video_index_row_accuracy": mean_boolean(results, "video_index_row_accuracy"),
        **{metric: mean_boolean(results, metric) for metric in TASK_METRICS},
    }


def markdown_report(report: dict[str, Any]) -> str:
    aggregate = report["aggregate"]
    lines = [
        "# Career-agent evaluation",
        "",
        f"- Model: `{report['model']}`",
        f"- Adapter: `{report['adapter'] or 'none'}`",
        f"- Backend: `{report['backend']}`",
        f"- Seeds: `{', '.join(str(seed) for seed in report['seeds'])}`",
        f"- Evaluation rows per seed: `{report['rows_per_seed']}`",
        "",
        "## Aggregate metrics",
        "",
        "| Metric | Result |",
        "|---|---:|",
    ]
    for name, value in aggregate.items():
        if name in {"evaluated_rows", "failed_rows"}:
            rendered = str(value)
        else:
            rendered = "n/a" if value is None else f"{value:.2%}"
        lines.append(f"| `{name}` | {rendered} |")
    lines.extend(["", "## Per-seed summary", "", "| Seed | Failed rows | URL grounding | Video grounding |", "|---:|---:|---:|---:|"])
    for seed, summary in report["per_seed"].items():
        lines.append(
            f"| {seed} | {summary['failed_rows']} | {summary['url_citation_grounding_rate']:.2%} | "
            f"{summary['video_index_grounding_accuracy']:.2%} |"
        )
    return "\n".join(lines) + "\n"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, help="Local/HF model path or endpoint model name.")
    parser.add_argument("--adapter", help="Optional local or Hub PEFT adapter path for local or vLLM inference.")
    parser.add_argument("--tokenizer", help="Optional tokenizer path; defaults to --model.")
    parser.add_argument("--backend", choices=("local", "vllm", "openai"), default="local")
    parser.add_argument("--base-url", default="http://localhost:8000/v1")
    parser.add_argument("--api-key-env", default="OPENAI_API_KEY")
    parser.add_argument("--eval-file", type=Path, default=Path("career_agent/data/processed/eval.jsonl"))
    parser.add_argument("--output-dir", type=Path, default=Path(tempfile.gettempdir()) / "career-agent-eval")
    parser.add_argument("--seeds", type=int, nargs="+", default=[42, 43, 44])
    parser.add_argument("--limit", type=int)
    parser.add_argument("--batch-size", type=int, default=16, help="Conversations per local GPU generation batch.")
    parser.add_argument("--max-new-tokens", type=int, default=1024)
    parser.add_argument("--max-input-tokens", type=int, default=8192)
    parser.add_argument("--dtype", choices=("auto", "bfloat16", "float16"), default="bfloat16")
    parser.add_argument("--tensor-parallel-size", type=int, default=1)
    parser.add_argument("--vllm-max-model-len", type=int, default=9216)
    parser.add_argument("--vllm-max-lora-rank", type=int, default=16)
    parser.add_argument("--timeout", type=float, default=180.0)
    parser.add_argument("--trust-remote-code", action="store_true")
    return parser.parse_args()


def build_backend(args: argparse.Namespace) -> GenerationBackend:
    if args.backend == "openai":
        if args.adapter:
            raise ValueError("--adapter belongs to the local backend; serve the adapter and pass its endpoint model name")
        return OpenAIBackend(args.model, args.base_url, args.api_key_env, args.timeout)
    if args.backend == "vllm":
        return VllmBackend(
            args.model,
            args.adapter,
            args.tokenizer,
            args.dtype,
            args.tensor_parallel_size,
            args.vllm_max_model_len,
            args.vllm_max_lora_rank,
            args.trust_remote_code,
        )
    return LocalBackend(
        args.model,
        args.adapter,
        args.tokenizer,
        args.dtype,
        args.max_input_tokens,
        args.trust_remote_code,
    )


def main() -> None:
    args = parse_args()
    if args.batch_size < 1:
        raise ValueError("--batch-size must be at least 1")
    rows = load_rows(args.eval_file, args.limit)
    backend = build_backend(args)
    per_seed_results = {}
    for seed in args.seeds:
        started_at = time.perf_counter()
        results = evaluate_seed(backend, rows, seed, args.max_new_tokens, args.batch_size)
        per_seed_results[str(seed)] = results
        elapsed_seconds = time.perf_counter() - started_at
        print(f"[seed {seed}] evaluated {len(results)}/{len(rows)} rows in {elapsed_seconds:.1f}s", flush=True)
    combined = [result for results in per_seed_results.values() for result in results]
    report = {
        "model": args.model,
        "adapter": args.adapter,
        "backend": args.backend,
        "seeds": args.seeds,
        "rows_per_seed": len(rows),
        "aggregate": summarize(combined),
        "per_seed": {seed: summarize(results) for seed, results in per_seed_results.items()},
        "results": per_seed_results,
    }
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    (args.output_dir / "summary.md").write_text(markdown_report(report), encoding="utf-8")
    print(f"wrote {args.output_dir / 'report.json'} and {args.output_dir / 'summary.md'}")


if __name__ == "__main__":
    main()
