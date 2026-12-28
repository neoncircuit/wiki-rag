"""Pipeline evaluation orchestrator.

Runs the full RAG pipeline against a ground-truth evaluation dataset,
collecting retrieval and generation metrics for each sample.  Produces
an :class:`EvaluationReport` with aggregate and per-query scores.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from src.evaluation.dataset import EvalDataset, EvalSample
from src.evaluation.generation_evaluator import GenerationEvaluator, GenerationResult
from src.evaluation.retrieval_evaluator import RetrievalEvaluator, RetrievalResult
from src.utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class EvaluationReport:
    """Aggregate results from evaluating a full eval dataset.

    Attributes:
        run_id: Unique identifier for this evaluation run.
        wiki_id: The wiki that was evaluated.
        pipeline_mode: Pipeline variant used (``"naive"``, ``"hybrid"``, etc.).
        model: RAG LLM model name.
        judge_model: Judge LLM model name.
        num_samples: Number of samples evaluated.
        mean_scores: Per-dimension mean scores across all samples.
        scores_by_difficulty: Mean scores broken down by difficulty tier.
        per_query_results: Full detail per query.
        timestamp: ISO-8601 timestamp of the run.
    """

    run_id: str
    wiki_id: str
    pipeline_mode: str
    model: str
    judge_model: str
    num_samples: int
    mean_scores: dict[str, float]
    scores_by_difficulty: dict[str, dict[str, float]]
    per_query_results: list[dict[str, Any]]
    timestamp: str = ""


class PipelineEvaluator:
    """Orchestrates full evaluation runs against a RAG pipeline.

    For each sample in the dataset, runs the pipeline, evaluates
    retrieval and generation quality, and aggregates results.

    Attributes:
        retrieval_evaluator: The retrieval quality evaluator.
        generation_evaluator: The generation quality evaluator.
    """

    def __init__(
        self,
        retrieval_evaluator: RetrievalEvaluator | None = None,
        generation_evaluator: GenerationEvaluator | None = None,
    ) -> None:
        """Initialize with optional custom evaluators.

        Args:
            retrieval_evaluator: Defaults to a new :class:`RetrievalEvaluator`.
            generation_evaluator: Must be provided if generation scoring is needed.
        """
        self.retrieval_evaluator = retrieval_evaluator or RetrievalEvaluator()
        self.generation_evaluator = generation_evaluator

    def evaluate(
        self,
        dataset: EvalDataset,
        wiki_id: str,
        pipeline_query_fn: Any,
        pipeline_mode: str = "naive",
        model: str = "unknown",
        judge_model: str = "unknown",
    ) -> EvaluationReport:
        """Run full evaluation against the pipeline.

        Args:
            dataset: The ground-truth evaluation dataset.
            wiki_id: Wiki identifier to query.
            pipeline_query_fn: A callable ``(wiki_id, question, top_k)`` returning
                a dict with ``answer``, ``sources``, and optionally ``usage``.
            pipeline_mode: Pipeline variant name for the report.
            model: RAG model name for the report.
            judge_model: Judge model name for the report.

        Returns:
            An :class:`EvaluationReport` with aggregate and per-query results.
        """
        per_query: list[dict[str, Any]] = []

        for sample in dataset:
            logger.info("Evaluating sample %s: %s", sample.id, sample.question[:60])

            start_time = time.monotonic()
            try:
                result = pipeline_query_fn(wiki_id, sample.question, top_k=5)
            except Exception as exc:
                logger.warning("Pipeline failed for sample %s: %s", sample.id, exc)
                per_query.append(self._error_result(sample, str(exc)))
                continue
            pipeline_latency_ms = (time.monotonic() - start_time) * 1000

            answer = result.get("answer", "")
            sources = result.get("sources", [])

            chunks_for_eval = self._sources_to_chunks(sources)

            retrieval_result = self.retrieval_evaluator.evaluate(sample, chunks_for_eval)

            generation_result: GenerationResult | None = None
            if self.generation_evaluator:
                context = self._format_sources_as_context(sources)
                generation_result = self.generation_evaluator.evaluate(
                    sample,
                    answer,
                    context=context,
                )

            per_query.append(
                self._build_query_result(
                    sample=sample,
                    answer=answer,
                    retrieval_result=retrieval_result,
                    generation_result=generation_result,
                    pipeline_latency_ms=pipeline_latency_ms,
                )
            )

        return self._aggregate(
            per_query=per_query,
            wiki_id=wiki_id,
            pipeline_mode=pipeline_mode,
            model=model,
            judge_model=judge_model,
            dataset=dataset,
        )

    @staticmethod
    def _sources_to_chunks(sources: list[dict]) -> list[dict]:
        """Convert pipeline source format to chunk format for evaluators.

        Args:
            sources: Source dicts from the pipeline with ``page_title``.

        Returns:
            List of chunk-like dicts with ``metadata.page_title``.
        """
        return [
            {
                "text": s.get("chunk_preview", ""),
                "metadata": {
                    "page_title": s.get("page_title", "Unknown"),
                    "page_url": s.get("page_url", ""),
                },
            }
            for s in sources
        ]

    @staticmethod
    def _format_sources_as_context(sources: list[dict]) -> str:
        """Format pipeline sources into a context string for generation eval.

        Args:
            sources: Source dicts from the pipeline.

        Returns:
            Formatted context string.
        """
        parts = []
        for i, source in enumerate(sources, 1):
            title = source.get("page_title", "Unknown")
            preview = source.get("chunk_preview", "")
            parts.append(f"[Source {i}] {title}\n{preview}")
        return "\n\n---\n\n".join(parts)

    @staticmethod
    def _error_result(sample: EvalSample, error: str) -> dict[str, Any]:
        """Build a per-query result dict for a failed pipeline call.

        Args:
            sample: The evaluation sample that failed.
            error: Error message.

        Returns:
            Dict with error info and zeroed metrics.
        """
        return {
            "question_id": sample.id,
            "question": sample.question,
            "difficulty": sample.difficulty,
            "category": sample.category,
            "error": error,
            "answer": "",
            "retrieval": {
                "source_recall": 0.0,
                "source_precision": 0.0,
                "mrr": 0.0,
            },
            "generation": {
                "faithfulness": 0,
                "relevance": 0,
                "completeness": 0,
                "entity_accuracy_llm": 0,
                "entity_accuracy_exact": 0.0,
                "key_fact_coverage": 0.0,
            },
            "pipeline_latency_ms": 0.0,
        }

    @staticmethod
    def _build_query_result(
        sample: EvalSample,
        answer: str,
        retrieval_result: RetrievalResult,
        generation_result: GenerationResult | None,
        pipeline_latency_ms: float,
    ) -> dict[str, Any]:
        """Build a per-query result dict from evaluation outputs.

        Args:
            sample: The evaluated sample.
            answer: The generated answer.
            retrieval_result: Retrieval metrics.
            generation_result: Generation metrics (may be None).
            pipeline_latency_ms: Pipeline call latency.

        Returns:
            Dict with all metrics for this query.
        """
        gen_dict = {}
        if generation_result:
            gen_dict = {
                "faithfulness": generation_result.faithfulness,
                "relevance": generation_result.relevance,
                "completeness": generation_result.completeness,
                "entity_accuracy_llm": generation_result.entity_accuracy_llm,
                "entity_accuracy_exact": generation_result.entity_accuracy_exact,
                "key_fact_coverage": generation_result.key_fact_coverage,
            }

        return {
            "question_id": sample.id,
            "question": sample.question,
            "difficulty": sample.difficulty,
            "category": sample.category,
            "answer": answer,
            "retrieval": {
                "source_recall": retrieval_result.source_recall,
                "source_precision": retrieval_result.source_precision,
                "mrr": retrieval_result.mrr,
                "num_chunks_retrieved": retrieval_result.num_chunks_retrieved,
                "expected_sources_found": retrieval_result.expected_sources_found,
                "expected_sources_missing": retrieval_result.expected_sources_missing,
            },
            "generation": gen_dict,
            "pipeline_latency_ms": pipeline_latency_ms,
        }

    def _aggregate(
        self,
        per_query: list[dict[str, Any]],
        wiki_id: str,
        pipeline_mode: str,
        model: str,
        judge_model: str,
        dataset: EvalDataset,
    ) -> EvaluationReport:
        """Aggregate per-query results into an EvaluationReport.

        Args:
            per_query: List of per-query result dicts.
            wiki_id: Wiki identifier.
            pipeline_mode: Pipeline variant name.
            model: RAG model name.
            judge_model: Judge model name.
            dataset: The original eval dataset.

        Returns:
            An :class:`EvaluationReport` with aggregate scores.
        """
        run_id = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
        valid = [q for q in per_query if "error" not in q]

        mean_scores = self._compute_means(valid)

        scores_by_difficulty: dict[str, dict[str, float]] = {}
        for difficulty in ("simple", "medium", "complex"):
            tier = [q for q in valid if q["difficulty"] == difficulty]
            if tier:
                scores_by_difficulty[difficulty] = self._compute_means(tier)

        return EvaluationReport(
            run_id=run_id,
            wiki_id=wiki_id,
            pipeline_mode=pipeline_mode,
            model=model,
            judge_model=judge_model,
            num_samples=len(dataset),
            mean_scores=mean_scores,
            scores_by_difficulty=scores_by_difficulty,
            per_query_results=per_query,
            timestamp=datetime.now(UTC).isoformat(),
        )

    @staticmethod
    def _compute_means(results: list[dict[str, Any]]) -> dict[str, float]:
        """Compute mean scores across a list of per-query results.

        Args:
            results: Per-query result dicts.

        Returns:
            Dict of metric name to mean value.
        """
        if not results:
            return {}

        metrics: dict[str, list[float]] = {}

        for q in results:
            for key in ("source_recall", "source_precision", "mrr"):
                val = q.get("retrieval", {}).get(key, 0.0)
                metrics.setdefault(key, []).append(val)

            gen = q.get("generation", {})
            if gen:
                for key in (
                    "faithfulness",
                    "relevance",
                    "completeness",
                    "entity_accuracy_llm",
                    "entity_accuracy_exact",
                    "key_fact_coverage",
                ):
                    val = gen.get(key, 0.0)
                    metrics.setdefault(key, []).append(float(val))

        return {k: sum(v) / len(v) for k, v in metrics.items()}

    @staticmethod
    def save_results(report: EvaluationReport, output_path: str | Path) -> None:
        """Save evaluation report as JSON file.

        Args:
            report: The evaluation report to save.
            output_path: File path to write to.
        """
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        data = {
            "run_id": report.run_id,
            "wiki_id": report.wiki_id,
            "pipeline_mode": report.pipeline_mode,
            "model": report.model,
            "judge_model": report.judge_model,
            "num_samples": report.num_samples,
            "mean_scores": report.mean_scores,
            "scores_by_difficulty": report.scores_by_difficulty,
            "timestamp": report.timestamp,
            "per_query": report.per_query_results,
        }

        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        logger.info("Results saved to %s", path)
