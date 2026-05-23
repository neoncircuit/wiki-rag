"""Tests for the adaptive RAG pipeline and query classifier."""

from typing import Any, Dict, Optional
from unittest.mock import MagicMock, patch

import pytest

from src.pipeline.adaptive_pipeline import AdaptiveRAGPipeline
from src.pipeline.query_classifier import QueryClassifier, QueryComplexity


class TestQueryComplexity:
    def test_enum_values(self):
        assert QueryComplexity.SIMPLE.value == "SIMPLE"
        assert QueryComplexity.MEDIUM.value == "MEDIUM"
        assert QueryComplexity.COMPLEX.value == "COMPLEX"


class TestQueryClassifier:
    def test_classify_simple(self):
        mock_llm = MagicMock()
        mock_llm.generate.return_value = "SIMPLE"
        classifier = QueryClassifier(mock_llm)
        result = classifier.classify("Who is Seong Gi-hun?")
        assert result == QueryComplexity.SIMPLE

    def test_classify_medium(self):
        mock_llm = MagicMock()
        mock_llm.generate.return_value = "MEDIUM"
        classifier = QueryClassifier(mock_llm)
        result = classifier.classify("Compare the VIPs and the guards")
        assert result == QueryComplexity.MEDIUM

    def test_classify_complex(self):
        mock_llm = MagicMock()
        mock_llm.generate.return_value = "COMPLEX"
        classifier = QueryClassifier(mock_llm)
        result = classifier.classify("How does the prize money relate to player debt and what happens to the losers' families?")
        assert result == QueryComplexity.COMPLEX

    def test_fallback_to_medium_on_llm_failure(self):
        mock_llm = MagicMock()
        mock_llm.generate.side_effect = Exception("API error")
        classifier = QueryClassifier(mock_llm)
        result = classifier.classify("Any question")
        assert result == QueryComplexity.MEDIUM

    def test_fallback_to_medium_on_unparseable(self):
        mock_llm = MagicMock()
        mock_llm.generate.return_value = "I cannot classify this"
        classifier = QueryClassifier(mock_llm)
        result = classifier.classify("Some question")
        assert result == QueryComplexity.MEDIUM

    def test_parse_case_insensitive(self):
        assert QueryClassifier._parse_response("simple") == QueryComplexity.SIMPLE
        assert QueryClassifier._parse_response("Medium") == QueryComplexity.MEDIUM
        assert QueryClassifier._parse_response("complex") == QueryComplexity.COMPLEX

    def test_parse_extracts_from_surrounding_text(self):
        result = QueryClassifier._parse_response("The query is MEDIUM complexity.")
        assert result == QueryComplexity.MEDIUM

    def test_parse_empty_response(self):
        assert QueryClassifier._parse_response("") == QueryComplexity.MEDIUM

    def test_llm_called_with_correct_params(self):
        mock_llm = MagicMock()
        mock_llm.generate.return_value = "SIMPLE"
        classifier = QueryClassifier(mock_llm)
        classifier.classify("Test query")

        mock_llm.generate.assert_called_once()
        call_kwargs = mock_llm.generate.call_args[1]
        assert call_kwargs["max_tokens"] == 16
        assert call_kwargs["temperature"] == 0.0


class TestAdaptiveRAGPipeline:
    @pytest.fixture
    def mock_llm(self):
        llm = MagicMock()
        return llm

    @pytest.fixture
    def mock_vector_store(self):
        return MagicMock()

    @pytest.fixture
    def mock_rag_pipeline(self):
        pipeline = MagicMock()
        pipeline.query.return_value = {
            "answer": "RAG answer",
            "sources": [{"page_title": "Page A", "page_url": "http://example.com"}],
            "usage": {"input_tokens": 100, "output_tokens": 50},
        }
        return pipeline

    def test_routes_simple_to_llm_only(self, mock_llm, mock_vector_store, mock_rag_pipeline):
        adaptive = AdaptiveRAGPipeline(
            llm=mock_llm,
            vector_store=mock_vector_store,
            rag_pipeline=mock_rag_pipeline,
        )

        mock_llm.generate.return_value = "SIMPLE"
        mock_llm.generate_with_sources.return_value = {
            "response": "Direct answer",
            "usage": {"input_tokens": 50, "output_tokens": 20},
        }

        result = adaptive.query("test-wiki", "Who is X?")

        assert result["answer"] == "Direct answer"
        assert "routing_decision" in result
        assert "SIMPLE" in result["routing_decision"]
        mock_rag_pipeline.query.assert_not_called()

    def test_routes_medium_to_rag(self, mock_llm, mock_vector_store, mock_rag_pipeline):
        adaptive = AdaptiveRAGPipeline(
            llm=mock_llm,
            vector_store=mock_vector_store,
            rag_pipeline=mock_rag_pipeline,
        )

        mock_llm.generate.return_value = "MEDIUM"

        result = adaptive.query("test-wiki", "Compare X and Y")

        assert result["answer"] == "RAG answer"
        assert "routing_decision" in result
        assert "MEDIUM" in result["routing_decision"]
        mock_rag_pipeline.query.assert_called_once()

    def test_routes_complex_to_agent(self, mock_llm, mock_vector_store, mock_rag_pipeline):
        mock_agent = MagicMock()
        mock_agent.run.return_value = {
            "answer": "Agent answer",
            "sources": [],
            "tool_trace": [{"iteration": 1, "tool": "search", "args": {"query": "test"}}],
            "iterations": 1,
        }

        adaptive = AdaptiveRAGPipeline(
            llm=mock_llm,
            vector_store=mock_vector_store,
            rag_pipeline=mock_rag_pipeline,
            agent=mock_agent,
        )

        mock_llm.generate.return_value = "COMPLEX"

        result = adaptive.query("test-wiki", "How does X relate to Y and Z?")

        assert result["answer"] == "Agent answer"
        assert "routing_decision" in result
        assert "COMPLEX" in result["routing_decision"]
        mock_agent.run.assert_called_once()
        mock_rag_pipeline.query.assert_not_called()

    def test_complex_falls_back_to_rag_without_agent(self, mock_llm, mock_vector_store, mock_rag_pipeline):
        adaptive = AdaptiveRAGPipeline(
            llm=mock_llm,
            vector_store=mock_vector_store,
            rag_pipeline=mock_rag_pipeline,
            agent=None,
        )

        mock_llm.generate.return_value = "COMPLEX"

        result = adaptive.query("test-wiki", "Complex multi-hop question")

        assert result["answer"] == "RAG answer"
        assert "routing_decision" in result
        mock_rag_pipeline.query.assert_called_once()

    def test_result_contains_routing_decision(self, mock_llm, mock_vector_store, mock_rag_pipeline):
        adaptive = AdaptiveRAGPipeline(
            llm=mock_llm,
            vector_store=mock_vector_store,
            rag_pipeline=mock_rag_pipeline,
        )

        mock_llm.generate.return_value = "MEDIUM"

        result = adaptive.query("test-wiki", "Any question")
        assert "routing_decision" in result
        assert "->" in result["routing_decision"]

    def test_llm_only_failure_returns_error_answer(self, mock_llm, mock_vector_store, mock_rag_pipeline):
        mock_llm.generate.return_value = "SIMPLE"
        mock_llm.generate_with_sources.side_effect = Exception("LLM down")

        adaptive = AdaptiveRAGPipeline(
            llm=mock_llm,
            vector_store=mock_vector_store,
            rag_pipeline=mock_rag_pipeline,
        )

        result = adaptive.query("test-wiki", "Who is X?")
        assert "Error" in result["answer"]
        assert result["sources"] == []

    def test_agent_failure_falls_back_to_rag(self, mock_llm, mock_vector_store, mock_rag_pipeline):
        mock_agent = MagicMock()
        mock_agent.run.side_effect = Exception("Agent failed")

        adaptive = AdaptiveRAGPipeline(
            llm=mock_llm,
            vector_store=mock_vector_store,
            rag_pipeline=mock_rag_pipeline,
            agent=mock_agent,
        )

        mock_llm.generate.return_value = "COMPLEX"

        result = adaptive.query("test-wiki", "Complex question")
        assert result["answer"] == "RAG answer"
        mock_rag_pipeline.query.assert_called_once()
