"""Tests for LLM-based reranking."""

from unittest.mock import MagicMock

import pytest

from src.retrieval.reranker import LLMReranker


def _make_candidates(count: int, text_prefix: str = "Chunk ") -> list:
    """Create mock candidate chunks."""
    return [
        {
            "text": f"{text_prefix}{i}",
            "metadata": {"page_title": f"Page {i // 2}", "chunk_index": i % 2},
        }
        for i in range(count)
    ]


def _make_llm_response(scores: str) -> MagicMock:
    """Create a mock LLM that returns a fixed score response."""
    mock_llm = MagicMock()
    mock_llm.generate.return_value = scores
    return mock_llm


class TestLLMReranker:
    def test_rerank_adds_scores(self):
        mock_llm = _make_llm_response("[9, 7, 5, 8, 6]")
        reranker = LLMReranker(mock_llm)
        candidates = _make_candidates(5)

        result = reranker.rerank("Query", candidates, top_k=5)

        assert len(result) == 5
        assert all("rerank_score" in r for r in result)
        assert result[0]["rerank_score"] == 9.0
        assert result[2]["rerank_score"] == 7.0
        assert result[4]["rerank_score"] == 5.0

    def test_rerank_sorts_by_score(self):
        mock_llm = _make_llm_response("[3, 9, 1, 8, 5]")
        reranker = LLMReranker(mock_llm)
        candidates = _make_candidates(5)

        result = reranker.rerank("Query", candidates, top_k=5)

        scores = [r["rerank_score"] for r in result]
        assert scores == sorted(scores, reverse=True)

    def test_rerank_limits_to_top_k(self):
        mock_llm = _make_llm_response("[10, 9, 8, 7, 6, 5, 4, 3, 2, 1]")
        reranker = LLMReranker(mock_llm)
        candidates = _make_candidates(10)

        result = reranker.rerank("Query", candidates, top_k=3)

        assert len(result) == 3
        assert result[0]["rerank_score"] == 10.0
        assert result[2]["rerank_score"] == 8.0

    def test_rerank_handles_empty_candidates(self):
        mock_llm = MagicMock()
        reranker = LLMReranker(mock_llm)

        result = reranker.rerank("Query", [], top_k=5)

        assert result == []
        assert not mock_llm.generate.called

    def test_rerank_handles_llm_failure(self):
        mock_llm = MagicMock()
        mock_llm.generate.side_effect = Exception("LLM error")
        reranker = LLMReranker(mock_llm)
        candidates = _make_candidates(3)

        result = reranker.rerank("Query", candidates, top_k=3)

        assert len(result) == 3
        assert all("rerank_score" not in r for r in result)

    def test_rerank_parses_json_array(self):
        mock_llm = _make_llm_response("[7.5, 8.2, 6.1]")
        reranker = LLMReranker(mock_llm)
        candidates = _make_candidates(3)

        result = reranker.rerank("Query", candidates)

        assert result[0]["rerank_score"] == 8.2
        assert result[1]["rerank_score"] == 7.5
        assert result[2]["rerank_score"] == 6.1

    def test_rerank_parses_text_numbers(self):
        mock_llm = _make_llm_response("7, 8, 6")
        reranker = LLMReranker(mock_llm)
        candidates = _make_candidates(3)

        result = reranker.rerank("Query", candidates)

        assert result[0]["rerank_score"] == 8.0
        assert result[1]["rerank_score"] == 7.0
        assert result[2]["rerank_score"] == 6.0

    def test_rerank_handles_score_count_mismatch(self):
        mock_llm = _make_llm_response("[9, 7]")
        reranker = LLMReranker(mock_llm)
        candidates = _make_candidates(3)

        result = reranker.rerank("Query", candidates, top_k=3)

        assert len(result) == 3
        assert all("rerank_score" not in r for r in result)

    def test_rerank_preserves_candidate_content(self):
        mock_llm = _make_llm_response("[9, 8]")
        reranker = LLMReranker(mock_llm)
        candidates = _make_candidates(2)

        result = reranker.rerank("Query", candidates)

        assert result[0]["text"] == "Chunk 0"
        assert result[0]["metadata"]["page_title"] == "Page 0"
        assert result[1]["text"] == "Chunk 1"

    def test_rerank_system_prompt(self):
        mock_llm = _make_llm_response("[7]")
        reranker = LLMReranker(mock_llm)
        candidates = _make_candidates(1)

        reranker.rerank("Query", candidates)

        call_args = mock_llm.generate.call_args
        assert "system_prompt" in call_args.kwargs
        assert "relevance scoring" in call_args.kwargs["system_prompt"].lower()
        assert call_args.kwargs["temperature"] == 0.2

    def test_rerank_passes_query_to_llm(self):
        mock_llm = _make_llm_response("[9]")
        reranker = LLMReranker(mock_llm)
        candidates = _make_candidates(1)

        reranker.rerank("What is the answer?", candidates)

        call_args = mock_llm.generate.call_args
        assert "What is the answer?" in call_args.kwargs["prompt"]

    def test_rerank_passes_candidates_to_llm(self):
        mock_llm = _make_llm_response("[9]")
        reranker = LLMReranker(mock_llm)
        candidates = _make_candidates(1)

        reranker.rerank("Query", candidates)

        call_args = mock_llm.generate.call_args
        assert "Chunk 0" in call_args.kwargs["prompt"]
        assert "[Passage 1]" in call_args.kwargs["prompt"]
