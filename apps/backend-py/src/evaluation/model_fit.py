"""Optional llmfit helper for hardware-fit checks of candidate models.

``llmfit`` estimates whether a catalog model fits local RAM, VRAM, context,
and generation speed. It does not measure instruction following, citation
quality, or wiki-grounded answer quality. Use ``eval`` and
``analyze-quality`` for those measurements.

The helper shells out to a host ``llmfit`` binary. It is not a Python
package dependency and tests inject a fake runner.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from collections.abc import Callable, Sequence
from typing import Any

from src.utils.logger import get_logger

logger = get_logger(__name__)

DEFAULT_MAX_CONTEXT = 8192

# Common Ollama tags mapped to llmfit catalog identifiers.
OLLAMA_CATALOG_NAMES: dict[str, str] = {
    "mistral": "mistralai/Mistral-7B-Instruct-v0.3",
    "mistral:latest": "mistralai/Mistral-7B-Instruct-v0.3",
    "qwen2.5:7b": "Qwen/Qwen2.5-7B-Instruct",
    "qwen2.5:3b": "Qwen/Qwen2.5-3B-Instruct",
    "qwen2.5:14b": "Qwen/Qwen2.5-14B-Instruct",
    "qwen2.5-coder:7b": "Qwen/Qwen2.5-Coder-7B-Instruct",
    "gemma3:4b": "google/gemma-3-4b-it",
    "deepseek-r1:8b": "deepseek-ai/DeepSeek-R1-Distill-Llama-8B",
    "deepseek-coder:6.7b": "deepseek-ai/deepseek-coder-6.7b-instruct",
    "qwen3.5:4b": "Qwen/Qwen3.5-4B",
    "qwen3.5:9b": "Qwen/Qwen3.5-9B",
}

Runner = Callable[[Sequence[str]], subprocess.CompletedProcess[str]]


class ModelFitError(Exception):
    """Raised when llmfit is missing or returns an unusable response."""


def resolve_catalog_name(model: str) -> str:
    """Map an Ollama tag or catalog name to an llmfit lookup string.

    Args:
        model: Ollama tag such as ``qwen2.5:7b``, or a catalog name.

    Returns:
        Catalog identifier passed to ``llmfit info``.
    """
    stripped = model.strip()
    return OLLAMA_CATALOG_NAMES.get(stripped, stripped)


def find_llmfit_binary() -> str | None:
    """Return the host ``llmfit`` executable path, if it is on ``PATH``.

    Returns:
        Absolute or ``PATH``-resolved binary path, or ``None``.
    """
    return shutil.which("llmfit")


def _default_runner(command: Sequence[str]) -> subprocess.CompletedProcess[str]:
    """Run ``llmfit`` and capture text output.

    Args:
        command: Argument vector beginning with the llmfit binary.

    Returns:
        Completed process with stdout and stderr captured as text.
    """
    return subprocess.run(
        list(command),
        capture_output=True,
        text=True,
        check=False,
    )


def _parse_info_payload(stdout: str, requested: str) -> dict[str, Any]:
    """Parse ``llmfit info --json`` stdout into a compact fit record.

    Args:
        stdout: Raw llmfit stdout.
        requested: Original model name supplied by the caller.

    Returns:
        Compact hardware-fit dictionary.

    Raises:
        ModelFitError: If stdout is not the expected JSON document.
    """
    text = stdout.strip()
    if not text.startswith("{"):
        raise ModelFitError(f"llmfit info for '{requested}' did not return JSON.")
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ModelFitError(f"llmfit info for '{requested}' returned invalid JSON.") from exc
    models = payload.get("models")
    if not isinstance(models, list) or not models:
        raise ModelFitError(f"llmfit info for '{requested}' returned no models.")
    model = models[0]
    if not isinstance(model, dict):
        raise ModelFitError(f"llmfit info for '{requested}' returned a malformed model row.")
    components = model.get("score_components") or {}
    system = payload.get("system") if isinstance(payload.get("system"), dict) else {}
    return {
        "requested": requested,
        "catalog_name": model.get("name"),
        "fit_level": model.get("fit_level"),
        "score": model.get("score"),
        "quality_rubric": components.get("quality"),
        "fit_component": components.get("fit"),
        "estimated_tps": model.get("estimated_tps"),
        "memory_required_gb": model.get("memory_required_gb"),
        "memory_available_gb": model.get("memory_available_gb"),
        "utilization_pct": model.get("utilization_pct"),
        "context_length": model.get("context_length"),
        "effective_context_length": model.get("effective_context_length"),
        "run_mode": model.get("run_mode"),
        "best_quant": model.get("best_quant"),
        "use_case": model.get("use_case"),
        "gpu_name": system.get("gpu_name"),
        "gpu_vram_gb": system.get("gpu_vram_gb"),
        "total_ram_gb": system.get("total_ram_gb"),
    }


def assess_model(
    model: str,
    max_context: int = DEFAULT_MAX_CONTEXT,
    runner: Runner | None = None,
    binary: str | None = None,
) -> dict[str, Any]:
    """Assess one candidate model with the host llmfit binary.

    Args:
        model: Ollama tag or llmfit catalog name.
        max_context: Context cap used for memory estimation.
        runner: Optional command runner. Tests inject a fake.
        binary: Optional llmfit path. Defaults to ``PATH`` lookup.

    Returns:
        Compact hardware-fit dictionary for the model.

    Raises:
        ModelFitError: If llmfit is missing or the lookup fails.
    """
    executable = binary if binary is not None else find_llmfit_binary()
    if not executable:
        raise ModelFitError(
            "llmfit is not installed on PATH. Install the optional host tool "
            "from https://github.com/AlexsJones/llmfit and retry."
        )
    catalog = resolve_catalog_name(model)
    command = [executable, "--max-context", str(max_context), "--json", "info", catalog]
    logger.info("Assessing model fit for '%s' via catalog '%s'", model, catalog)
    completed = (runner or _default_runner)(command)
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "unknown error").strip()
        raise ModelFitError(f"llmfit info failed for '{model}': {detail}")
    return _parse_info_payload(completed.stdout, model)


def assess_models(
    models: Sequence[str],
    max_context: int = DEFAULT_MAX_CONTEXT,
    runner: Runner | None = None,
    binary: str | None = None,
) -> list[dict[str, Any]]:
    """Assess several candidate models in request order.

    Args:
        models: Ollama tags or catalog names.
        max_context: Context cap used for memory estimation.
        runner: Optional command runner. Tests inject a fake.
        binary: Optional llmfit path. Defaults to ``PATH`` lookup.

    Returns:
        List of compact hardware-fit dictionaries.
    """
    return [assess_model(model, max_context=max_context, runner=runner, binary=binary) for model in models]
