"""Tests for the LLM evaluation judge."""

import json
from unittest.mock import MagicMock

import pytest

from src.evaluation.judge import LLMJudge


@pytest.fixture
def mock_llm() -> MagicMock:
    """Create a mock LLM that returns JSON responses."""
    llm = MagicMock()
    llm.generate.return_value = json.dumps({"score": 8, "reasoning": "Mostly correct."})
    return llm


@pytest.fixture
def judge(mock_llm: MagicMock) -> LLMJudge:
    """Create an LLMJudge with a mock LLM."""
    return LLMJudge(llm=mock_llm)


class TestLLMJudge:
    def test_parses_valid_json_response(self, judge: LLMJudge) -> None:
        result = judge.score(
            "faithfulness",
            question="Who is Player 456?",
            expected_answer="Seong Gi Hun",
            generated_answer="Player 456 is Seong Gi Hun.",
            context="[Source 1] Seong Gi Hun is Player 456.",
        )
        assert result.score == 8
        assert result.reasoning == "Mostly correct."

    def test_calls_llm_with_temperature_zero(self, judge: LLMJudge, mock_llm: MagicMock) -> None:
        judge.score("relevance", question="Q", generated_answer="A")
        call_kwargs = mock_llm.generate.call_args.kwargs
        assert call_kwargs["temperature"] == 0.0

    def test_falls_back_to_regex_on_invalid_json(self, mock_llm: MagicMock) -> None:
        mock_llm.generate.return_value = "I give this a score: 7 because it is good."
        judge = LLMJudge(llm=mock_llm)
        result = judge.score("relevance", question="Q", generated_answer="A")
        assert result.score == 7

    @pytest.mark.parametrize(
        "reply", ['```json\n{"score": 7, "reasoning": "Good"}\n```', '{"score": 7, "reasoning": "Cut off mid sen']
    )
    def test_reads_score_from_fenced_or_truncated_json(self, mock_llm: MagicMock, reply: str) -> None:
        mock_llm.generate.return_value = reply
        assert LLMJudge(llm=mock_llm).score("relevance", question="Q", generated_answer="A").score == 7

    def test_clamps_score_above_10(self, mock_llm: MagicMock) -> None:
        mock_llm.generate.return_value = json.dumps({"score": 15, "reasoning": "Too high"})
        judge = LLMJudge(llm=mock_llm)
        result = judge.score("relevance", question="Q", generated_answer="A")
        assert result.score == 10

    def test_clamps_score_below_0(self, mock_llm: MagicMock) -> None:
        mock_llm.generate.return_value = json.dumps({"score": -3, "reasoning": "Negative"})
        judge = LLMJudge(llm=mock_llm)
        result = judge.score("relevance", question="Q", generated_answer="A")
        assert result.score == 0

    def test_handles_empty_response(self, mock_llm: MagicMock) -> None:
        mock_llm.generate.return_value = ""
        judge = LLMJudge(llm=mock_llm)
        result = judge.score("relevance", question="Q", generated_answer="A")
        assert result.score == 0

    def test_handles_non_numeric_score(self, mock_llm: MagicMock) -> None:
        mock_llm.generate.return_value = json.dumps({"score": "high", "reasoning": "Good"})
        judge = LLMJudge(llm=mock_llm)
        result = judge.score("relevance", question="Q", generated_answer="A")
        assert result.score == 0

    def test_raises_on_unknown_dimension(self, judge: LLMJudge) -> None:
        with pytest.raises(ValueError, match="Unknown dimension"):
            judge.score("nonexistent", question="Q", generated_answer="A")

    def test_passes_key_facts_for_completeness(self, judge: LLMJudge, mock_llm: MagicMock) -> None:
        judge.score(
            "completeness",
            question="Q",
            generated_answer="A",
            key_facts=["Fact 1", "Fact 2"],
        )
        prompt = mock_llm.generate.call_args.kwargs["prompt"]
        assert "Fact 1" in prompt
        assert "Fact 2" in prompt

    def test_passes_entity_pairs_for_entity_accuracy(self, judge: LLMJudge, mock_llm: MagicMock) -> None:
        judge.score(
            "entity_accuracy",
            question="Q",
            generated_answer="A",
            entity_pairs={"Player 456": "Seong Gi Hun"},
        )
        prompt = mock_llm.generate.call_args.kwargs["prompt"]
        assert "Player 456" in prompt
        assert "Seong Gi Hun" in prompt
