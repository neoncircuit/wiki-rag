"""Tests for retrieval quality evaluation."""

import pytest

from src.evaluation.dataset import EvalSample
from src.evaluation.retrieval_evaluator import RetrievalEvaluator


def _make_sample(
    expected_sources: list[str],
    question_id: str = "test",
) -> EvalSample:
    """Create a minimal EvalSample for testing."""
    return EvalSample(
        id=question_id,
        question="Test question",
        expected_answer="Test answer",
        key_facts=[],
        entity_pairs={},
        expected_sources=expected_sources,
        difficulty="simple",
        category="test",
    )


def _make_chunk(page_title: str) -> dict:
    """Create a minimal chunk dict with metadata."""
    return {"text": "content", "metadata": {"page_title": page_title}}


class TestRetrievalEvaluator:
    def test_perfect_recall_and_precision(self) -> None:
        evaluator = RetrievalEvaluator()
        sample = _make_sample(["Seong Gi Hun", "Squid Game"])
        chunks = [_make_chunk("Seong Gi Hun"), _make_chunk("Squid Game")]

        result = evaluator.evaluate(sample, chunks)
        assert result.source_recall == 1.0
        assert result.source_precision == 1.0
        assert result.mrr == 1.0

    def test_partial_recall(self) -> None:
        evaluator = RetrievalEvaluator()
        sample = _make_sample(["A", "B", "C"])
        chunks = [_make_chunk("A"), _make_chunk("D")]

        result = evaluator.evaluate(sample, chunks)
        assert result.source_recall == pytest.approx(1 / 3)
        assert result.source_precision == pytest.approx(0.5)

    def test_zero_recall_when_nothing_found(self) -> None:
        evaluator = RetrievalEvaluator()
        sample = _make_sample(["A", "B"])
        chunks = [_make_chunk("C"), _make_chunk("D")]

        result = evaluator.evaluate(sample, chunks)
        assert result.source_recall == 0.0
        assert result.source_precision == 0.0
        assert result.mrr == 0.0

    def test_mrr_with_correct_source_at_rank_2(self) -> None:
        evaluator = RetrievalEvaluator()
        sample = _make_sample(["Target"])
        chunks = [_make_chunk("Other"), _make_chunk("Target")]

        result = evaluator.evaluate(sample, chunks)
        assert result.mrr == 0.5

    def test_mrr_with_correct_source_at_rank_3(self) -> None:
        evaluator = RetrievalEvaluator()
        sample = _make_sample(["Target"])
        chunks = [_make_chunk("X"), _make_chunk("Y"), _make_chunk("Target")]

        result = evaluator.evaluate(sample, chunks)
        assert result.mrr == pytest.approx(1 / 3)

    def test_empty_retrieved_chunks(self) -> None:
        evaluator = RetrievalEvaluator()
        sample = _make_sample(["A"])

        result = evaluator.evaluate(sample, [])
        assert result.source_recall == 0.0
        assert result.source_precision == 0.0
        assert result.mrr == 0.0
        assert result.num_chunks_retrieved == 0

    def test_empty_expected_sources(self) -> None:
        evaluator = RetrievalEvaluator()
        sample = _make_sample([])
        chunks = [_make_chunk("A")]

        result = evaluator.evaluate(sample, chunks)
        assert result.source_recall == 1.0

    def test_tracks_found_and_missing_sources(self) -> None:
        evaluator = RetrievalEvaluator()
        sample = _make_sample(["A", "B", "C"])
        chunks = [_make_chunk("A"), _make_chunk("B")]

        result = evaluator.evaluate(sample, chunks)
        assert result.expected_sources_found == ["A", "B"]
        assert result.expected_sources_missing == ["C"]

    def test_counts_chunks_retrieved(self) -> None:
        evaluator = RetrievalEvaluator()
        sample = _make_sample(["A"])
        chunks = [_make_chunk("A") for _ in range(5)]

        result = evaluator.evaluate(sample, chunks)
        assert result.num_chunks_retrieved == 5

    def test_duplicate_chunks_count_toward_precision(self) -> None:
        evaluator = RetrievalEvaluator()
        sample = _make_sample(["A"])
        chunks = [_make_chunk("A"), _make_chunk("A"), _make_chunk("B")]

        result = evaluator.evaluate(sample, chunks)
        assert result.source_recall == 1.0
        assert result.source_precision == pytest.approx(2 / 3)

    def test_hyphen_normalization_in_recall(self) -> None:
        evaluator = RetrievalEvaluator()
        sample = _make_sample(["Seong Gi Hun"])
        chunks = [_make_chunk("Seong Gi-hun")]

        result = evaluator.evaluate(sample, chunks)
        assert result.source_recall == 1.0
        assert result.source_precision == 1.0

    def test_case_insensitive_matching(self) -> None:
        evaluator = RetrievalEvaluator()
        sample = _make_sample(["squid game"])
        chunks = [_make_chunk("Squid Game")]

        result = evaluator.evaluate(sample, chunks)
        assert result.source_recall == 1.0

    def test_combined_hyphen_and_case_normalization(self) -> None:
        evaluator = RetrievalEvaluator()
        sample = _make_sample(["HWANG IN HO"])
        chunks = [_make_chunk("Hwang In-ho")]

        result = evaluator.evaluate(sample, chunks)
        assert result.source_recall == 1.0
        assert result.source_precision == 1.0
        assert result.mrr == 1.0

    def test_mrr_with_normalized_title(self) -> None:
        evaluator = RetrievalEvaluator()
        sample = _make_sample(["Oh Il Nam"])
        chunks = [_make_chunk("Other"), _make_chunk("Oh Il-nam")]

        result = evaluator.evaluate(sample, chunks)
        assert result.mrr == 0.5

    def test_precision_with_normalized_titles(self) -> None:
        evaluator = RetrievalEvaluator()
        sample = _make_sample(["Seong Gi Hun"])
        chunks = [_make_chunk("Seong Gi-hun"), _make_chunk("Seong Gi-hun"), _make_chunk("Other")]

        result = evaluator.evaluate(sample, chunks)
        assert result.source_precision == pytest.approx(2 / 3)

    def test_original_titles_in_found_and_missing(self) -> None:
        evaluator = RetrievalEvaluator()
        sample = _make_sample(["Seong Gi Hun", "Hwang In Ho"])
        chunks = [_make_chunk("Seong Gi-hun")]

        result = evaluator.evaluate(sample, chunks)
        assert result.expected_sources_found == ["Seong Gi Hun"]
        assert result.expected_sources_missing == ["Hwang In Ho"]

    def test_no_false_positive_normalization(self) -> None:
        evaluator = RetrievalEvaluator()
        sample = _make_sample(["Kang Sae Byeok"])
        chunks = [_make_chunk("Seong Gi Hun")]

        result = evaluator.evaluate(sample, chunks)
        assert result.source_recall == 0.0
        assert "Kang Sae Byeok" in result.expected_sources_missing
