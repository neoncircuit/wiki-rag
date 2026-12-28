"""Paired quality analysis report types and aggregation helpers."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from src.evaluation.generation_evaluator import GenerationResult
from src.evaluation.retrieval_evaluator import RetrievalResult
from src.utils.logger import get_logger

logger = get_logger(__name__)

RETRIEVAL_KEYS = ("source_recall", "source_precision", "mrr")
GENERATION_KEYS = (
    "faithfulness",
    "relevance",
    "completeness",
    "entity_accuracy_llm",
    "entity_accuracy_exact",
    "key_fact_coverage",
)


@dataclass
class QualityAnalysisReport:
    """Aggregate paired-quality results for one wiki.

    Attributes:
        run_id: Unique identifier for this analysis run.
        wiki_id: Wiki that was analysed.
        pipeline_mode: Pipeline variant used.
        mode: ``retrieval``, ``generation``, or ``full``.
        model: RAG LLM model name.
        judge_model: Judge LLM model name, or empty in retrieval-only mode.
        num_pairs: Number of pairs scored.
        mean_specific: Mean metrics for specific prompts.
        mean_vague: Mean metrics for vague prompts.
        mean_gap: Specific minus vague means. Positive means specific scored higher.
        vague_recall_drop_count: Pairs where vague recall was lower than specific.
        pairs: Per-pair detail.
        timestamp: ISO-8601 timestamp of the run.
    """

    run_id: str
    wiki_id: str
    pipeline_mode: str
    mode: str
    model: str
    judge_model: str
    num_pairs: int
    mean_specific: dict[str, float]
    mean_vague: dict[str, float]
    mean_gap: dict[str, float]
    vague_recall_drop_count: int
    pairs: list[dict[str, Any]]
    timestamp: str = ""


def side_payload(
    question: str,
    answer: str,
    retrieval: RetrievalResult,
    generation: GenerationResult | None,
    latency_ms: float,
) -> dict[str, Any]:
    """Build a per-variant result dict."""
    payload: dict[str, Any] = {
        "question": question,
        "answer": answer,
        "retrieval": {
            "source_recall": retrieval.source_recall,
            "source_precision": retrieval.source_precision,
            "mrr": retrieval.mrr,
            "num_chunks_retrieved": retrieval.num_chunks_retrieved,
            "expected_sources_found": retrieval.expected_sources_found,
            "expected_sources_missing": retrieval.expected_sources_missing,
        },
        "generation": {},
        "pipeline_latency_ms": latency_ms,
    }
    if generation is not None:
        payload["generation"] = {
            "faithfulness": generation.faithfulness,
            "relevance": generation.relevance,
            "completeness": generation.completeness,
            "entity_accuracy_llm": generation.entity_accuracy_llm,
            "entity_accuracy_exact": generation.entity_accuracy_exact,
            "key_fact_coverage": generation.key_fact_coverage,
        }
    return payload


def error_side(question: str, error: str) -> dict[str, Any]:
    """Build a zeroed result for a failed pipeline call."""
    return {
        "question": question,
        "answer": "",
        "error": error,
        "retrieval": {"source_recall": 0.0, "source_precision": 0.0, "mrr": 0.0},
        "generation": {},
        "pipeline_latency_ms": 0.0,
    }


def metric_map(side: dict[str, Any]) -> dict[str, float]:
    """Flatten retrieval and generation metrics from one side."""
    values: dict[str, float] = {}
    retrieval = side.get("retrieval", {})
    for key in RETRIEVAL_KEYS:
        values[key] = float(retrieval.get(key, 0.0))
    generation = side.get("generation", {})
    if generation:
        for key in GENERATION_KEYS:
            values[key] = float(generation.get(key, 0.0))
    return values


def metric_gap(specific: dict[str, Any], vague: dict[str, Any]) -> dict[str, float]:
    """Return specific-minus-vague metric deltas."""
    left = metric_map(specific)
    right = metric_map(vague)
    keys = set(left) | set(right)
    return {key: left.get(key, 0.0) - right.get(key, 0.0) for key in sorted(keys)}


def mean_metrics(sides: list[dict[str, Any]]) -> dict[str, float]:
    """Compute mean metrics across scored sides."""
    if not sides:
        return {}
    buckets: dict[str, list[float]] = {}
    for side in sides:
        for key, value in metric_map(side).items():
            buckets.setdefault(key, []).append(value)
    return {key: sum(values) / len(values) for key, values in buckets.items()}


def build_report(
    scored: list[dict[str, Any]],
    wiki_id: str,
    pipeline_mode: str,
    mode: str,
    model: str,
    judge_model: str,
) -> QualityAnalysisReport:
    """Aggregate per-pair scores into a report."""
    mean_specific = mean_metrics([row["specific"] for row in scored])
    mean_vague = mean_metrics([row["vague"] for row in scored])
    mean_gap = {
        key: mean_specific.get(key, 0.0) - mean_vague.get(key, 0.0)
        for key in sorted(set(mean_specific) | set(mean_vague))
    }
    drops = sum(
        1
        for row in scored
        if float(row["vague"]["retrieval"].get("source_recall", 0.0))
        < float(row["specific"]["retrieval"].get("source_recall", 0.0))
    )
    return QualityAnalysisReport(
        run_id=datetime.now(UTC).strftime("%Y%m%d_%H%M%S"),
        wiki_id=wiki_id,
        pipeline_mode=pipeline_mode,
        mode=mode,
        model=model,
        judge_model=judge_model,
        num_pairs=len(scored),
        mean_specific=mean_specific,
        mean_vague=mean_vague,
        mean_gap=mean_gap,
        vague_recall_drop_count=drops,
        pairs=scored,
        timestamp=datetime.now(UTC).isoformat(),
    )


def save_results(report: QualityAnalysisReport, output_path: str | Path) -> None:
    """Write a quality analysis report as JSON.

    Args:
        report: Report to serialise.
        output_path: Destination file path.
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "run_id": report.run_id,
        "wiki_id": report.wiki_id,
        "analysis": "paired",
        "pipeline_mode": report.pipeline_mode,
        "mode": report.mode,
        "model": report.model,
        "judge_model": report.judge_model,
        "num_pairs": report.num_pairs,
        "mean_specific": report.mean_specific,
        "mean_vague": report.mean_vague,
        "mean_gap": report.mean_gap,
        "vague_recall_drop_count": report.vague_recall_drop_count,
        "timestamp": report.timestamp,
        "pairs": report.pairs,
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    logger.info("Paired quality results saved to %s", path)
