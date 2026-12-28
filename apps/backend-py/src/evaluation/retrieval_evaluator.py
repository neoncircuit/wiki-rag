"""Retrieval quality evaluator.

Computes deterministic metrics for retrieval quality: source recall,
source precision, and mean reciprocal rank (MRR).  Does not require
an LLM -- all metrics are computed from chunk metadata.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field

from src.evaluation.dataset import EvalSample


def _normalize_title(title: str) -> str:
    """Normalize a page title for fuzzy comparison.

    Handles differences between Fandom wiki page titles (which use hyphens
    in Korean romanised names like ``"Seong Gi-hun"``) and eval dataset
    entries (which use spaces like ``"Seong Gi Hun"``).

    Args:
        title: Raw page title string.

    Returns:
        Normalised title suitable for comparison.
    """
    title = unicodedata.normalize("NFC", title)
    title = title.lower()
    title = title.replace("-", " ")
    title = " ".join(title.split())
    return title


@dataclass
class RetrievalResult:
    """Metrics from evaluating retrieval for a single query.

    Attributes:
        question_id: Identifier of the evaluated sample.
        source_recall: Fraction of expected sources found in retrieved chunks.
        source_precision: Fraction of retrieved chunks from expected sources.
        mrr: Mean reciprocal rank of the first correct source.
        num_chunks_retrieved: Total number of chunks returned.
        expected_sources_found: Expected sources that were found.
        expected_sources_missing: Expected sources that were not found.
    """

    question_id: str
    source_recall: float
    source_precision: float
    mrr: float
    num_chunks_retrieved: int
    expected_sources_found: list[str] = field(default_factory=list)
    expected_sources_missing: list[str] = field(default_factory=list)


class RetrievalEvaluator:
    """Evaluates retrieval quality against ground-truth expected sources.

    Computes source recall, source precision, and MRR from the titles
    of retrieved chunks compared to the expected source pages in the
    evaluation sample.
    """

    def evaluate(
        self,
        sample: EvalSample,
        retrieved_chunks: list[dict],
    ) -> RetrievalResult:
        """Evaluate retrieval results for a single sample.

        Args:
            sample: The ground-truth evaluation sample.
            retrieved_chunks: Chunks returned by the retriever.  Each chunk
                must have a ``metadata`` dict with a ``page_title`` key.

        Returns:
            A :class:`RetrievalResult` with computed metrics.
        """
        expected = set(sample.expected_sources)
        retrieved_titles = [chunk.get("metadata", {}).get("page_title", "") for chunk in retrieved_chunks]

        expected_to_norm = {_normalize_title(t): t for t in expected}
        retrieved_norm_list = [_normalize_title(t) for t in retrieved_titles]

        expected_norm_set = set(expected_to_norm.keys())
        retrieved_norm_set = set(retrieved_norm_list)

        found_norm = expected_norm_set & retrieved_norm_set
        missing_norm = expected_norm_set - retrieved_norm_set

        source_recall = len(found_norm) / len(expected) if expected else 1.0

        relevant_chunks = sum(1 for t in retrieved_norm_list if t in expected_norm_set)
        source_precision = relevant_chunks / len(retrieved_titles) if retrieved_titles else 0.0

        mrr = self._compute_mrr(retrieved_norm_list, expected_norm_set)

        return RetrievalResult(
            question_id=sample.id,
            source_recall=source_recall,
            source_precision=source_precision,
            mrr=mrr,
            num_chunks_retrieved=len(retrieved_chunks),
            expected_sources_found=sorted(expected_to_norm[n] for n in found_norm),
            expected_sources_missing=sorted(expected_to_norm[n] for n in missing_norm),
        )

    @staticmethod
    def _compute_mrr(
        retrieved_titles: list[str],
        expected_sources: set[str],
    ) -> float:
        """Compute Mean Reciprocal Rank of the first correct source.

        Both inputs should be pre-normalised (lowered, hyphens replaced)
        so that matching is resilient to minor formatting differences.

        Args:
            retrieved_titles: Ordered list of normalised page titles.
            expected_sources: Set of normalised expected page titles.

        Returns:
            Reciprocal rank of the first matching source (0.0 if none found).
        """
        for rank, title in enumerate(retrieved_titles, start=1):
            if title in expected_sources:
                return 1.0 / rank
        return 0.0
