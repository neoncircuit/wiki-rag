"""Tests for generation quality evaluation."""

from unittest.mock import MagicMock

import pytest

from src.evaluation.dataset import EvalSample
from src.evaluation.generation_evaluator import GenerationEvaluator
from src.evaluation.judge import JudgeResult


def _make_sample(
    key_facts: list[str] | None = None,
    entity_pairs: dict[str, str] | None = None,
) -> EvalSample:
    """Create a minimal EvalSample for testing."""
    return EvalSample(
        id="test_001",
        question="Who is Player 456?",
        expected_answer="Player 456 is Seong Gi Hun.",
        key_facts=["Player 456 is Seong Gi Hun"] if key_facts is None else key_facts,
        entity_pairs={"Player 456": "Seong Gi Hun"} if entity_pairs is None else entity_pairs,
        expected_sources=["Seong Gi Hun"],
        difficulty="simple",
        category="character",
    )


@pytest.fixture
def mock_judge() -> MagicMock:
    """Create a mock judge that returns fixed scores."""
    judge = MagicMock()
    judge.score.return_value = JudgeResult(score=8, reasoning="Good answer.")
    return judge


@pytest.fixture
def evaluator(mock_judge: MagicMock) -> GenerationEvaluator:
    """Create a GenerationEvaluator with a mock judge."""
    return GenerationEvaluator(judge=mock_judge)


class TestGenerationEvaluator:
    def test_returns_all_judge_dimensions(self, evaluator: GenerationEvaluator) -> None:
        sample = _make_sample()
        result = evaluator.evaluate(sample, "Player 456 is Seong Gi Hun.")
        assert result.faithfulness == 8
        assert result.relevance == 8
        assert result.completeness == 8
        assert result.entity_accuracy_llm == 8

    def test_includes_deterministic_entity_accuracy(self, evaluator: GenerationEvaluator) -> None:
        sample = _make_sample(entity_pairs={"Player 456": "Seong Gi Hun"})
        result = evaluator.evaluate(sample, "Player 456 is Seong Gi Hun.")
        assert result.entity_accuracy_exact == 1.0

    def test_deterministic_entity_accuracy_partial(self, evaluator: GenerationEvaluator) -> None:
        sample = _make_sample(entity_pairs={"Player 456": "Seong Gi Hun", "Front Man": "Hwang In Ho"})
        result = evaluator.evaluate(sample, "Player 456 is Seong Gi Hun.")
        assert result.entity_accuracy_exact == pytest.approx(0.5)

    def test_deterministic_entity_accuracy_none(self, evaluator: GenerationEvaluator) -> None:
        sample = _make_sample(entity_pairs={"Player 456": "Seong Gi Hun"})
        result = evaluator.evaluate(sample, "The Front Man is Hwang In Ho.")
        assert result.entity_accuracy_exact == 0.0

    def test_empty_entity_pairs_gives_perfect_score(self, evaluator: GenerationEvaluator) -> None:
        sample = _make_sample(entity_pairs={})
        result = evaluator.evaluate(sample, "Some answer.")
        assert result.entity_accuracy_exact == 1.0

    def test_key_fact_coverage_all_present(self, evaluator: GenerationEvaluator) -> None:
        sample = _make_sample(key_facts=["Player 456 is Seong Gi Hun", "He is the protagonist"])
        result = evaluator.evaluate(sample, "Player 456 is Seong Gi Hun and he is the protagonist.")
        assert result.key_fact_coverage == 1.0

    def test_key_fact_coverage_partial(self, evaluator: GenerationEvaluator) -> None:
        sample = _make_sample(key_facts=["Player 456 is Seong Gi Hun", "He has a daughter"])
        result = evaluator.evaluate(sample, "Player 456 is Seong Gi Hun.")
        assert result.key_fact_coverage == 0.5

    def test_key_fact_coverage_none(self, evaluator: GenerationEvaluator) -> None:
        sample = _make_sample(key_facts=["Player 456 is Seong Gi Hun"])
        result = evaluator.evaluate(sample, "The Front Man runs the games.")
        assert result.key_fact_coverage == 0.0

    def test_empty_key_facts_gives_perfect_coverage(self, evaluator: GenerationEvaluator) -> None:
        sample = _make_sample(key_facts=[])
        result = evaluator.evaluate(sample, "Some answer.")
        assert result.key_fact_coverage == 1.0

    def test_stores_reasoning_per_dimension(self, evaluator: GenerationEvaluator) -> None:
        sample = _make_sample()
        result = evaluator.evaluate(sample, "Player 456 is Seong Gi Hun.")
        assert "faithfulness" in result.dimension_reasoning
        assert "relevance" in result.dimension_reasoning
        assert "completeness" in result.dimension_reasoning
        assert "entity_accuracy" in result.dimension_reasoning

    def test_passes_context_to_judge_for_faithfulness(
        self,
        evaluator: GenerationEvaluator,
        mock_judge: MagicMock,
    ) -> None:
        sample = _make_sample()
        evaluator.evaluate(sample, "Answer", context="[Source 1] Some context.")
        faithfulness_call = mock_judge.score.call_args_list[0]
        ctx = faithfulness_call.kwargs.get("context", "")
        assert "Some context" in ctx

    def test_case_insensitive_entity_matching(self, evaluator: GenerationEvaluator) -> None:
        sample = _make_sample(entity_pairs={"Player 456": "Seong Gi Hun"})
        result = evaluator.evaluate(sample, "player 456 is SEONG GI HUN.")
        assert result.entity_accuracy_exact == 1.0

    def test_long_key_fact_partial_match(self, evaluator: GenerationEvaluator) -> None:
        sample = _make_sample(
            key_facts=["Seong Gi Hun enters the games to win prize money for his family"],
        )
        result = evaluator.evaluate(
            sample,
            "Seong Gi Hun enters the games to win money for his family and mother.",
        )
        assert result.key_fact_coverage == 1.0
