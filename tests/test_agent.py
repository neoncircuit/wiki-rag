"""Tests for the retrieval agent."""

from typing import Any, Dict
from unittest.mock import MagicMock, call

import pytest

from src.pipeline.agent import RetrievalAgent


@pytest.fixture
def mock_llm():
    return MagicMock()


@pytest.fixture
def mock_retriever():
    retriever = MagicMock()
    retriever.retrieve.return_value = [
        {
            "text": "Content about dragon claws.",
            "metadata": {"page_title": "Dragon claws", "page_url": "http://example.com/wiki/Dragon_claws"},
            "distance": 0.5,
        },
        {
            "text": "Content about combat mechanics.",
            "metadata": {"page_title": "Combat", "page_url": "http://example.com/wiki/Combat"},
            "distance": 0.8,
        },
    ]
    return retriever


@pytest.fixture
def agent(mock_llm, mock_retriever):
    return RetrievalAgent(
        llm=mock_llm,
        retriever=mock_retriever,
        max_iterations=5,
    )


class TestParseToolCall:
    def test_parse_search(self):
        result = RetrievalAgent._parse_tool_call('search(query="dragon claws")')
        assert result is not None
        assert result["tool"] == "search"
        assert result["args"]["query"] == "dragon claws"

    def test_parse_lookup(self):
        result = RetrievalAgent._parse_tool_call('lookup(page_title="Dragon claws")')
        assert result is not None
        assert result["tool"] == "lookup"
        assert result["args"]["page_title"] == "Dragon claws"

    def test_parse_summarize(self):
        result = RetrievalAgent._parse_tool_call('summarize(topic="combat", context="some text")')
        assert result is not None
        assert result["tool"] == "summarize"
        assert result["args"]["topic"] == "combat"
        assert result["args"]["context"] == "some text"

    def test_parse_finish(self):
        result = RetrievalAgent._parse_tool_call('finish(answer="Dragon claws are a weapon.")')
        assert result is not None
        assert result["tool"] == "finish"
        assert result["args"]["answer"] == "Dragon claws are a weapon."

    def test_parse_with_single_quotes(self):
        result = RetrievalAgent._parse_tool_call("search(query='dragon claws')")
        assert result is not None
        assert result["tool"] == "search"
        assert result["args"]["query"] == "dragon claws"

    def test_parse_invalid_tool(self):
        result = RetrievalAgent._parse_tool_call('invalid_tool(query="test")')
        assert result is None

    def test_parse_empty(self):
        assert RetrievalAgent._parse_tool_call("") is None

    def test_parse_plain_text(self):
        assert RetrievalAgent._parse_tool_call("I think the answer is dragon claws.") is None

    def test_parse_extracts_first_line_with_tool(self):
        response = 'search(query="dragon claws")\nSome extra text'
        result = RetrievalAgent._parse_tool_call(response)
        assert result is not None
        assert result["tool"] == "search"

    def test_parse_multiline_response(self):
        response = "Let me think about that...\n\nsearch(query=\"dragon claws\")"
        result = RetrievalAgent._parse_tool_call(response)
        assert result is not None
        assert result["tool"] == "search"


class TestAgentExecution:
    def test_single_search_then_finish(self, agent, mock_llm, mock_retriever):
        mock_llm.generate.side_effect = [
            'search(query="dragon claws stats")',
            'finish(answer="Dragon claws are a special attack weapon.")',
        ]

        result = agent.run("test-wiki", "What are dragon claws?")

        assert result["answer"] == "Dragon claws are a special attack weapon."
        assert result["iterations"] == 2
        assert len(result["tool_trace"]) == 2
        assert result["tool_trace"][0]["tool"] == "search"
        assert result["tool_trace"][1]["tool"] == "finish"

    def test_multiple_tool_calls_before_finish(self, agent, mock_llm, mock_retriever):
        mock_llm.generate.side_effect = [
            'search(query="dragon claws")',
            'lookup(page_title="Dragon claws")',
            'finish(answer="Dragon claws are powerful melee weapons.")',
        ]

        result = agent.run("test-wiki", "Tell me about dragon claws")

        assert result["answer"] == "Dragon claws are powerful melee weapons."
        assert result["iterations"] == 3
        assert len(result["tool_trace"]) == 3
        assert result["tool_trace"][0]["tool"] == "search"
        assert result["tool_trace"][1]["tool"] == "lookup"
        assert result["tool_trace"][2]["tool"] == "finish"

    def test_max_iterations_forces_finish(self, agent, mock_llm, mock_retriever):
        short_agent = RetrievalAgent(
            llm=mock_llm,
            retriever=mock_retriever,
            max_iterations=2,
        )

        mock_llm.generate.side_effect = [
            'search(query="dragon claws")',
            'search(query="combat")',
        ]

        mock_llm.generate.__doc__ = "generate method"

        short_agent._compose_fallback_answer = MagicMock(
            return_value="Fallback answer from collected context."
        )

        result = short_agent.run("test-wiki", "Complex question")

        assert result["iterations"] == 2
        short_agent._compose_fallback_answer.assert_called_once()

    def test_fallback_on_parse_failure(self, agent, mock_llm, mock_retriever):
        mock_llm.generate.return_value = "I cannot determine the right tool."

        result = agent.run("test-wiki", "Some question")

        assert "answer" in result
        assert result["iterations"] == 1

    def test_parse_failure_triggers_vector_retrieval(self, agent, mock_llm, mock_retriever):
        mock_llm.generate.return_value = "Not a tool call."
        mock_llm.generate.side_effect = [
            "Not a tool call.",
            "Still not a tool call.",
            "Also not a tool call.",
        ]

        agent._compose_fallback_answer = MagicMock(
            return_value="Fallback from vector retrieval."
        )

        result = agent.run("test-wiki", "Some question")

        assert result["answer"] == "Fallback from vector retrieval."
        mock_retriever.retrieve.assert_called()

    def test_sources_built_from_trace(self, agent, mock_llm, mock_retriever):
        mock_llm.generate.side_effect = [
            'search(query="dragon claws")',
            'lookup(page_title="Combat")',
            'finish(answer="Answer here.")',
        ]

        result = agent.run("test-wiki", "Question")

        sources = result["sources"]
        assert len(sources) == 2
        assert sources[0]["page_title"] == "dragon claws"
        assert sources[1]["page_title"] == "Combat"


class TestToolExecution:
    def test_search_tool_calls_retriever(self, mock_llm, mock_retriever):
        agent = RetrievalAgent(llm=mock_llm, retriever=mock_retriever)
        agent._wiki_id = "test-wiki"
        result = agent._tool_search("dragon claws", top_k=5)

        assert "Dragon claws" in result
        assert "Combat" in result
        mock_retriever.retrieve.assert_called_once_with("test-wiki", "dragon claws", top_k=5)

    def test_search_tool_empty_query(self, mock_llm, mock_retriever):
        agent = RetrievalAgent(llm=mock_llm, retriever=mock_retriever)
        agent._wiki_id = "test-wiki"
        result = agent._tool_search("", top_k=5)
        assert "Error" in result

    def test_search_tool_no_results(self, mock_llm):
        retriever = MagicMock()
        retriever.retrieve.return_value = []
        agent = RetrievalAgent(llm=mock_llm, retriever=retriever)
        agent._wiki_id = "test-wiki"
        result = agent._tool_search("nonexistent", top_k=5)
        assert "No results" in result

    def test_lookup_tool(self, mock_llm, mock_retriever):
        agent = RetrievalAgent(llm=mock_llm, retriever=mock_retriever)
        agent._wiki_id = "test-wiki"
        result = agent._tool_lookup("Dragon claws")
        assert "Dragon claws" in result
        assert "Content about dragon claws" in result

    def test_lookup_tool_with_knowledge_graph(self, mock_llm, mock_retriever):
        kg = MagicMock()
        kg.get_page_metadata.return_value = {
            "wiki_id": "test-wiki",
            "page_title": "Dragon claws",
            "summary": "Dragon claws are a weapon.",
            "page_url": None,
            "page_id": None,
            "chunk_count": 0,
        }

        retriever = MagicMock()
        retriever.retrieve.return_value = []

        agent = RetrievalAgent(llm=mock_llm, retriever=retriever, knowledge_graph=kg)
        agent._wiki_id = "test-wiki"
        result = agent._tool_lookup("Dragon claws")
        assert "Dragon claws are a weapon." in result

    def test_summarize_tool(self, mock_llm, mock_retriever):
        mock_llm.generate.return_value = "Dragon claws are melee weapons."
        agent = RetrievalAgent(llm=mock_llm, retriever=mock_retriever)
        result = agent._tool_summarize("dragon claws", "Some context about dragon claws.")
        assert "melee weapons" in result

    def test_summarize_tool_missing_args(self, mock_llm, mock_retriever):
        agent = RetrievalAgent(llm=mock_llm, retriever=mock_retriever)
        result = agent._tool_summarize("", "")
        assert "Error" in result

    def test_unknown_tool(self, mock_llm, mock_retriever):
        agent = RetrievalAgent(llm=mock_llm, retriever=mock_retriever)
        result = agent._execute_tool("fly", {}, 5)
        assert "Unknown tool" in result


class TestAgentInit:
    def test_init_with_knowledge_graph(self, mock_llm, mock_retriever):
        kg = MagicMock()
        agent = RetrievalAgent(llm=mock_llm, retriever=mock_retriever, knowledge_graph=kg)
        assert agent._knowledge_graph is kg

    def test_init_default_max_iterations(self, mock_llm, mock_retriever):
        agent = RetrievalAgent(llm=mock_llm, retriever=mock_retriever)
        assert agent._max_iterations == 5

    def test_init_custom_max_iterations(self, mock_llm, mock_retriever):
        agent = RetrievalAgent(llm=mock_llm, retriever=mock_retriever, max_iterations=10)
        assert agent._max_iterations == 10
