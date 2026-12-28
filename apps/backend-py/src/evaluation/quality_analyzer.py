"""Paired specific-vs-vague response quality analysis.

Runs the same information need twice -- once with a detailed prompt and
once with an underspecified prompt -- then reports retrieval metrics and,
when requested, generation metrics plus the gap between the two sides.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

from src.evaluation.generation_evaluator import GenerationEvaluator, GenerationResult
from src.evaluation.paired_dataset import PairedDataset, PairedEvalSample
from src.evaluation.pipeline_evaluator import PipelineEvaluator
from src.evaluation.quality_report import (
    QualityAnalysisReport,
    build_report,
    error_side,
    metric_gap,
    save_results,
    side_payload,
)
from src.evaluation.retrieval_evaluator import RetrievalEvaluator
from src.utils.logger import get_logger

logger = get_logger(__name__)

QueryFn = Callable[[str, str, int], dict[str, Any]]


class PairedQualityAnalyzer:
    """Compares retrieval and answer quality for paired prompts.

    Attributes:
        retrieval_evaluator: Deterministic retrieval scorer.
        generation_evaluator: Optional generation scorer.
    """

    def __init__(
        self,
        retrieval_evaluator: RetrievalEvaluator | None = None,
        generation_evaluator: GenerationEvaluator | None = None,
    ) -> None:
        """Initialize with optional custom evaluators.

        Args:
            retrieval_evaluator: Defaults to a new :class:`RetrievalEvaluator`.
            generation_evaluator: Required when generation scoring is requested.
        """
        self.retrieval_evaluator = retrieval_evaluator or RetrievalEvaluator()
        self.generation_evaluator = generation_evaluator

    def analyze(
        self,
        dataset: PairedDataset,
        wiki_id: str,
        pipeline_query_fn: QueryFn,
        pipeline_mode: str = "naive",
        mode: str = "retrieval",
        model: str = "unknown",
        judge_model: str = "",
        top_k: int = 5,
    ) -> QualityAnalysisReport:
        """Score specific and vague prompts for every pair belonging to ``wiki_id``.

        Args:
            dataset: Paired evaluation dataset.
            wiki_id: Wiki identifier to query. Pairs for other wikis are ignored.
            pipeline_query_fn: Callable ``(wiki_id, question, top_k)`` returning
                a pipeline result dict with ``answer`` and ``sources``.
            pipeline_mode: Pipeline variant name for the report.
            mode: ``retrieval``, ``generation``, or ``full``.
            model: RAG model name for the report.
            judge_model: Judge model name for the report.
            top_k: Retrieval depth passed to the pipeline.

        Returns:
            A :class:`QualityAnalysisReport` with per-pair and aggregate gaps.

        Raises:
            ValueError: If the dataset has no pairs for ``wiki_id``, or if
                generation scoring is requested without a generation evaluator.
        """
        pairs = dataset.for_wiki(wiki_id)
        if not pairs:
            raise ValueError(f"No paired samples for wiki_id '{wiki_id}'.")
        if mode in ("full", "generation") and self.generation_evaluator is None:
            raise ValueError("Generation scoring requires a generation evaluator.")

        scored: list[dict[str, Any]] = []
        for pair in pairs:
            logger.info("Analysing pair %s for wiki '%s'", pair.id, wiki_id)
            specific = self._score_side(pair, "specific", wiki_id, pipeline_query_fn, mode, top_k)
            vague = self._score_side(pair, "vague", wiki_id, pipeline_query_fn, mode, top_k)
            scored.append(
                {
                    "id": pair.id,
                    "wiki_id": pair.wiki_id,
                    "expected_sources": pair.expected_sources,
                    "specific": specific,
                    "vague": vague,
                    "gap": metric_gap(specific, vague),
                }
            )

        return build_report(
            scored=scored,
            wiki_id=wiki_id,
            pipeline_mode=pipeline_mode,
            mode=mode,
            model=model,
            judge_model=judge_model,
        )

    def _score_side(
        self,
        pair: PairedEvalSample,
        variant: str,
        wiki_id: str,
        pipeline_query_fn: QueryFn,
        mode: str,
        top_k: int,
    ) -> dict[str, Any]:
        """Run the pipeline for one prompt variant and score the result.

        Args:
            pair: The paired sample.
            variant: ``specific`` or ``vague``.
            wiki_id: Wiki identifier.
            pipeline_query_fn: Pipeline query callable.
            mode: Analysis scope.
            top_k: Retrieval depth.

        Returns:
            Dict with the question, answer, retrieval metrics, and optional
            generation metrics.
        """
        sample = pair.to_eval_sample(variant)
        start = time.monotonic()
        try:
            result = pipeline_query_fn(wiki_id, sample.question, top_k)
        except Exception as exc:
            logger.warning("Pipeline failed for pair %s (%s): %s", pair.id, variant, exc)
            return error_side(sample.question, str(exc))

        latency_ms = (time.monotonic() - start) * 1000
        answer = str(result.get("answer", ""))
        sources = list(result.get("sources", []))
        retrieval = self.retrieval_evaluator.evaluate(
            sample,
            PipelineEvaluator._sources_to_chunks(sources),
        )
        generation: GenerationResult | None = None
        if mode in ("full", "generation") and self.generation_evaluator is not None:
            generation = self.generation_evaluator.evaluate(
                sample,
                answer,
                context=PipelineEvaluator._format_sources_as_context(sources),
            )
        return side_payload(sample.question, answer, retrieval, generation, latency_ms)

    save_results = staticmethod(save_results)
