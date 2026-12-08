"""Tests for deterministic evaluation backend configuration."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

from career_agent.eval_agent import VllmBackend


def test_vllm_backend_forwards_max_lora_rank() -> None:
    captured: dict[str, object] = {}

    class FakeLLM:
        def __init__(self, **kwargs: object) -> None:
            captured.update(kwargs)

        def get_tokenizer(self) -> object:
            return object()

    fake_vllm = SimpleNamespace(LLM=FakeLLM, SamplingParams=object)
    with patch("career_agent.eval_agent.importlib.import_module", return_value=fake_vllm):
        VllmBackend("model", None, None, "bfloat16", 1, 9216, 32, False)

    assert captured["max_lora_rank"] == 32
