"""Tests for query transformation."""

from unittest.mock import MagicMock

import pytest

from src.retrieval.query_transformer import QueryTransformer


def _make_llm_response(text: str) -> MagicMock:
    """Create a mock LLM that returns a fixed response."""
    mock_llm = MagicMock()
    mock_llm.generate.return_value = text
    return mock_llm


class TestQueryExpansion:
    def test_expand_generates_paraphrases(self):
        mock_llm = _make_llm_response("What are dragon claws?\nHow do dragon claws work?\nDragon claws stats")
        transformer = QueryTransformer(mock_llm)

        result = transformer.expand("What are dragon claws?", count=3)

        assert len(result) == 4
        assert "What are dragon claws?" in result
        assert len(result[0]) == len("What are dragon claws?")
        mock_llm.generate.assert_called_once()

    def test_expand_includes_original(self):
        mock_llm = _make_llm_response("Paraphrase 1\nParaphrase 2")
        transformer = QueryTransformer(mock_llm)

        result = transformer.expand("Original query")

        assert result[0] == "Original query"
        assert len(result) == 3

    def test_expand_handles_numbered_list(self):
        mock_llm = _make_llm_response("1. Query one\n2. Query two\n3. Query three")
        transformer = QueryTransformer(mock_llm)

        result = transformer.expand("Test", count=3)

        assert "Query one" in result
        assert "Query two" in result
        assert "Query three" in result
        assert all(not p.startswith("1.") and not p.startswith("2.") and not p.startswith("3.") for p in result[1:])

    def test_expand_handles_bullet_list(self):
        mock_llm = _make_llm_response("* Bullet one\n- Bullet two\n* Bullet three")
        transformer = QueryTransformer(mock_llm)

        result = transformer.expand("Test")

        assert "Bullet one" in result
        assert "Bullet two" in result
        assert "Bullet three" in result

    def test_expand_handles_llm_failure(self):
        mock_llm = MagicMock()
        mock_llm.generate.side_effect = Exception("LLM error")
        transformer = QueryTransformer(mock_llm)

        result = transformer.expand("Test")

        assert result == ["Test"]

    def test_expand_handles_empty_response(self):
        mock_llm = _make_llm_response("")
        transformer = QueryTransformer(mock_llm)

        result = transformer.expand("Test")

        assert result == ["Test"]

    def test_expand_limits_paraphrases(self):
        mock_llm = _make_llm_response("One\nTwo\nThree\nFour\nFive")
        transformer = QueryTransformer(mock_llm)

        result = transformer.expand("Test", count=3)

        assert len(result) == 4
        assert "One" in result
        assert "Two" in result
        assert "Three" in result
        assert "Four" not in result
        assert "Five" not in result


class TestHyDE:
    def test_hypothetical_document_generates_text(self):
        mock_llm = _make_llm_response("Dragon claws are a powerful weapon...")
        transformer = QueryTransformer(mock_llm)

        result = transformer.hypothetical_document("What are dragon claws?")

        assert result == "Dragon claws are a powerful weapon..."
        mock_llm.generate.assert_called_once()

    def test_hypothetical_document_handles_failure(self):
        mock_llm = MagicMock()
        mock_llm.generate.side_effect = Exception("LLM error")
        transformer = QueryTransformer(mock_llm)

        result = transformer.hypothetical_document("Test")

        assert result == ""

    def test_hypothetical_document_system_prompt(self):
        mock_llm = _make_llm_response("Document text")
        transformer = QueryTransformer(mock_llm)

        transformer.hypothetical_document("Query")

        call_args = mock_llm.generate.call_args
        assert "system_prompt" in call_args.kwargs
        assert "document generation" in call_args.kwargs["system_prompt"].lower()
        assert call_args.kwargs["temperature"] == 0.7


class TestTransform:
    def test_transform_expand_only(self):
        mock_llm = MagicMock()
        mock_llm.generate.return_value = "Paraphrase 1\nParaphrase 2"
        transformer = QueryTransformer(mock_llm)

        result = transformer.transform("Original", methods=["expand"])

        assert result["original_query"] == "Original"
        assert "expanded_queries" in result
        assert "hypothetical_document" not in result
        assert len(result["expanded_queries"]) == 3

    def test_transform_hyde_only(self):
        mock_llm = _make_llm_response("Hypothetical document")
        transformer = QueryTransformer(mock_llm)

        result = transformer.transform("Query", methods=["hyde"])

        assert result["original_query"] == "Query"
        assert "hypothetical_document" in result
        assert "expanded_queries" not in result
        assert result["hypothetical_document"] == "Hypothetical document"

    def test_transform_both_methods(self):
        mock_llm = MagicMock()
        mock_llm.generate.side_effect = ["Para1\nPara2", "HyDE doc"]
        transformer = QueryTransformer(mock_llm)

        result = transformer.transform("Q", methods=["expand", "hyde"])

        assert result["original_query"] == "Q"
        assert "expanded_queries" in result
        assert "hypothetical_document" in result
        assert "Para1" in result["expanded_queries"]

    def test_transform_defaults_to_expand(self):
        mock_llm = _make_llm_response("Para1\nPara2")
        transformer = QueryTransformer(mock_llm)

        result = transformer.transform("Query", methods=None)

        assert "expanded_queries" in result
        assert "hypothetical_document" not in result

    def test_transform_empty_methods(self):
        mock_llm = MagicMock()
        transformer = QueryTransformer(mock_llm)

        result = transformer.transform("Query", methods=[])

        assert result["original_query"] == "Query"
        assert "expanded_queries" not in result
        assert "hypothetical_document" not in result
        assert not mock_llm.generate.called

    def test_transform_custom_expansion_count(self):
        mock_llm = _make_llm_response("One\nTwo")
        transformer = QueryTransformer(mock_llm)

        result = transformer.transform("Query", methods=["expand"], expansion_count=2)

        assert len(result["expanded_queries"]) == 3
