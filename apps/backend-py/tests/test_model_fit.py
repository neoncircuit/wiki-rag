"""Offline tests for the optional llmfit hardware-fit helper."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Sequence

import pytest

from src.evaluation.model_fit import (
    ModelFitError,
    assess_model,
    assess_models,
    resolve_catalog_name,
)


def _completed(
    stdout: str,
    returncode: int = 0,
    stderr: str = "",
) -> subprocess.CompletedProcess[str]:
    """Build a fake completed process."""
    return subprocess.CompletedProcess(
        args=["llmfit"],
        returncode=returncode,
        stdout=stdout,
        stderr=stderr,
    )


def _info_json(name: str = "Qwen/Qwen2.5-7B-Instruct") -> str:
    """Return a minimal llmfit info JSON document."""
    payload = {
        "system": {"gpu_name": "NVIDIA GeForce RTX 3070 Ti", "gpu_vram_gb": 8.0, "total_ram_gb": 15.58},
        "models": [
            {
                "name": name,
                "fit_level": "Perfect",
                "score": 86.7,
                "score_components": {"quality": 79.0, "fit": 67.1, "speed": 100.0, "context": 100.0},
                "estimated_tps": 58.5,
                "memory_required_gb": 7.03,
                "memory_available_gb": 8.0,
                "utilization_pct": 87.9,
                "context_length": 32768,
                "effective_context_length": 8192,
                "run_mode": "GPU",
                "best_quant": "Q6_K",
                "use_case": "Instruction following, chat",
                "extra_future_key": "ignored",
            }
        ],
    }
    return json.dumps(payload)


def test_resolve_catalog_name_maps_ollama_tags() -> None:
    """Known Ollama tags resolve to llmfit catalog identifiers."""
    assert resolve_catalog_name("mistral") == "mistralai/Mistral-7B-Instruct-v0.3"
    assert resolve_catalog_name("qwen2.5:7b") == "Qwen/Qwen2.5-7B-Instruct"
    assert resolve_catalog_name("Qwen/Qwen2.5-7B-Instruct") == "Qwen/Qwen2.5-7B-Instruct"


def test_assess_model_parses_fake_llmfit_json() -> None:
    """A fake runner is enough to parse fit, memory, and context fields."""
    captured: list[Sequence[str]] = []

    def runner(command: Sequence[str]) -> subprocess.CompletedProcess[str]:
        captured.append(command)
        return _completed(_info_json())

    result = assess_model("qwen2.5:7b", runner=runner, binary="/usr/bin/llmfit")
    assert result["requested"] == "qwen2.5:7b"
    assert result["catalog_name"] == "Qwen/Qwen2.5-7B-Instruct"
    assert result["fit_level"] == "Perfect"
    assert result["estimated_tps"] == 58.5
    assert result["memory_required_gb"] == 7.03
    assert result["effective_context_length"] == 8192
    assert captured[0][:4] == ["/usr/bin/llmfit", "--max-context", "8192", "--json"]
    assert captured[0][-1] == "Qwen/Qwen2.5-7B-Instruct"


def test_assess_model_requires_llmfit_binary() -> None:
    """Missing llmfit fails closed instead of inventing hardware scores."""
    with pytest.raises(ModelFitError, match="not installed"):
        assess_model("mistral", runner=lambda command: _completed(_info_json()), binary="")


def test_assess_model_rejects_non_json_stdout() -> None:
    """Non-JSON llmfit output is treated as a hard failure."""

    def runner(command: Sequence[str]) -> subprocess.CompletedProcess[str]:
        return _completed("Fit Analysis: Perfect")

    with pytest.raises(ModelFitError, match="did not return JSON"):
        assess_model("mistral", runner=runner, binary="/usr/bin/llmfit")


def test_assess_models_preserves_request_order() -> None:
    """Batch assessment keeps the caller order."""

    def runner(command: Sequence[str]) -> subprocess.CompletedProcess[str]:
        catalog = command[-1]
        return _completed(_info_json(catalog))

    rows = assess_models(["mistral", "qwen2.5:7b"], runner=runner, binary="/usr/bin/llmfit")
    assert [row["requested"] for row in rows] == ["mistral", "qwen2.5:7b"]
    assert rows[0]["catalog_name"] == "mistralai/Mistral-7B-Instruct-v0.3"
