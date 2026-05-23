"""Tests for the feedback loop and concept extraction."""

import json
import time
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional
from unittest.mock import MagicMock

import pytest

from src.knowledge.feedback_loop import FeedbackLoop
from src.knowledge.knowledge_graph import KnowledgeGraph


@pytest.fixture
def temp_dir():
    with tempfile.TemporaryDirectory() as d:
        yield Path(d)


@pytest.fixture
def feedback_file(temp_dir):
    return temp_dir / "feedback.jsonl"


@pytest.fixture
def kg(temp_dir):
    db_path = temp_dir / "test_kg.db"
    graph = KnowledgeGraph(db_path=db_path)
    yield graph
    graph.close()


class TestRecordInteraction:
    def test_records_single_interaction(self, feedback_file):
        fb = FeedbackLoop(feedback_file=feedback_file)
        result = fb.record_interaction(
            query="Who is Gi-hun?",
            wiki_id="squid-game",
            answer="Seong Gi-hun is the protagonist.",
            sources=[{"page_title": "Seong Gi-hun"}, {"page_title": "Squid Game"}],
        )
        assert result["recorded"] is True
        assert feedback_file.exists()

    def test_appends_multiple_interactions(self, feedback_file):
        fb = FeedbackLoop(feedback_file=feedback_file)
        fb.record_interaction("Q1", "wiki1", "A1")
        fb.record_interaction("Q2", "wiki1", "A2")

        lines = feedback_file.read_text(encoding="utf-8").strip().splitlines()
        assert len(lines) == 2

    def test_jsonl_format(self, feedback_file):
        fb = FeedbackLoop(feedback_file=feedback_file)
        fb.record_interaction(
            query="Test question",
            wiki_id="test-wiki",
            answer="Test answer",
            sources=[{"page_title": "Page A"}],
        )

        lines = feedback_file.read_text(encoding="utf-8").strip().splitlines()
        record = json.loads(lines[0])
        assert record["query"] == "Test question"
        assert record["wiki_id"] == "test-wiki"
        assert record["answer"] == "Test answer"
        assert record["source_titles"] == ["Page A"]
        assert record["source_count"] == 1
        assert "timestamp" in record

    def test_no_sources_records_empty_list(self, feedback_file):
        fb = FeedbackLoop(feedback_file=feedback_file)
        result = fb.record_interaction("Q", "w", "A", sources=None)

        lines = feedback_file.read_text(encoding="utf-8").strip().splitlines()
        record = json.loads(lines[0])
        assert record["source_titles"] == []
        assert record["source_count"] == 0
        assert result["recorded"] is True

    def test_no_sources_empty_list(self, feedback_file):
        fb = FeedbackLoop(feedback_file=feedback_file)
        fb.record_interaction("Q", "w", "A", sources=[])

        lines = feedback_file.read_text(encoding="utf-8").strip().splitlines()
        record = json.loads(lines[0])
        assert record["source_count"] == 0


class TestConceptExtraction:
    def test_no_llm_returns_empty_concepts(self, feedback_file):
        fb = FeedbackLoop(llm=None, feedback_file=feedback_file)
        concepts = fb._extract_concepts("Q", "A")
        assert concepts == []

    def test_llm_extracts_concepts(self, feedback_file):
        mock_llm = MagicMock()
        mock_llm.generate.return_value = '["squid game", "seong gi-hun", "player 456"]'

        fb = FeedbackLoop(llm=mock_llm, feedback_file=feedback_file)
        concepts = fb._extract_concepts(
            query="Who is Gi-hun?",
            answer="Seong Gi-hun is Player 456 in Squid Game.",
        )
        assert concepts == ["squid game", "seong gi-hun", "player 456"]
        mock_llm.generate.assert_called_once()

    def test_llm_failure_returns_empty_concepts(self, feedback_file):
        mock_llm = MagicMock()
        mock_llm.generate.side_effect = Exception("API error")

        fb = FeedbackLoop(llm=mock_llm, feedback_file=feedback_file)
        concepts = fb._extract_concepts("Q", "A")
        assert concepts == []

    def test_concepts_stored_in_knowledge_graph(self, feedback_file, kg):
        mock_llm = MagicMock()
        mock_llm.generate.return_value = '["dragon claws", "combat"]'

        fb = FeedbackLoop(llm=mock_llm, knowledge_graph=kg, feedback_file=feedback_file)
        fb._store_concepts("test-wiki", ["Dragon claws"], ["dragon claws", "combat"])

        concepts = kg.get_concepts("test-wiki", "Dragon claws")
        assert "dragon claws" in concepts
        assert "combat" in concepts

    def test_no_knowledge_graph_skips_storage(self, feedback_file):
        mock_llm = MagicMock()
        mock_llm.generate.return_value = '["concept1"]'

        fb = FeedbackLoop(llm=mock_llm, knowledge_graph=None, feedback_file=feedback_file)
        fb._store_concepts("w", ["Page X"], ["concept1"])

    def test_no_source_titles_skips_concept_storage(self, feedback_file, kg):
        mock_llm = MagicMock()
        mock_llm.generate.return_value = '["concept1"]'

        fb = FeedbackLoop(llm=mock_llm, knowledge_graph=kg, feedback_file=feedback_file)
        fb._store_concepts("w", [], ["concept1"])

        assert kg.get_concepts("w", "anything") == []

    def test_concept_deduplication(self, feedback_file, kg):
        mock_llm = MagicMock()
        mock_llm.generate.return_value = '["dragon", "dragon", "claws"]'

        fb = FeedbackLoop(llm=mock_llm, knowledge_graph=kg, feedback_file=feedback_file)
        concepts = fb._extract_concepts("Q", "A")
        assert concepts == ["dragon", "claws"]

    def test_concepts_increment_on_repeated_extraction(self, feedback_file, kg):
        fb = FeedbackLoop(llm=None, knowledge_graph=kg, feedback_file=feedback_file)
        fb._store_concepts("w", ["P"], ["dragon"])
        fb._store_concepts("w", ["P"], ["dragon"])

        cur = kg._conn.cursor()
        cur.execute(
            "SELECT mention_count FROM concept_mentions WHERE wiki_id='w' AND page_title='P' AND concept='dragon'"
        )
        row = cur.fetchone()
        assert row is not None
        assert row[0] == 2

    def test_background_enrichment_stores_concepts(self, feedback_file, kg):
        mock_llm = MagicMock()
        mock_llm.generate.return_value = '["dragon claws"]'

        fb = FeedbackLoop(llm=mock_llm, knowledge_graph=kg, feedback_file=feedback_file)
        fb.record_interaction(
            query="What are dragon claws?",
            wiki_id="test-wiki",
            answer="Dragon claws are a weapon.",
            sources=[{"page_title": "Dragon claws"}],
        )

        time.sleep(0.5)

        concepts = kg.get_concepts("test-wiki", "Dragon claws")
        assert "dragon claws" in concepts


class TestParseConcepts:
    def test_parse_json_array(self):
        result = FeedbackLoop._parse_concepts('["dragon", "combat", "melee"]')
        assert result == ["dragon", "combat", "melee"]

    def test_parse_plain_text_lines(self):
        result = FeedbackLoop._parse_concepts("concept one\nconcept two")
        assert "concept one" in result
        assert "concept two" in result

    def test_parse_strips_brackets_and_quotes(self):
        result = FeedbackLoop._parse_concepts('["dragon claws", "combat"]')
        assert result == ["dragon claws", "combat"]

    def test_parse_filters_short_items(self):
        result = FeedbackLoop._parse_concepts('["a", "dragon", "claws"]')
        assert "a" not in result
        assert "dragon" in result

    def test_parse_deduplicates(self):
        result = FeedbackLoop._parse_concepts('["dragon", "dragon", "claws"]')
        assert result == ["dragon", "claws"]

    def test_parse_empty_string(self):
        result = FeedbackLoop._parse_concepts("")
        assert result == []

    def test_parse_non_json_non_list(self):
        result = FeedbackLoop._parse_concepts("just some text")
        assert len(result) == 1
        assert "just some text" in result


class TestGetRecentInteractions:
    def test_empty_file(self, feedback_file):
        fb = FeedbackLoop(feedback_file=feedback_file)
        assert fb.get_recent_interactions() == []

    def test_nonexistent_file(self, feedback_file):
        fb = FeedbackLoop(feedback_file=feedback_file)
        assert fb.get_recent_interactions() == []

    def test_returns_most_recent_first(self, feedback_file):
        fb = FeedbackLoop(feedback_file=feedback_file)
        fb.record_interaction("Q1", "w1", "A1")
        fb.record_interaction("Q2", "w2", "A2")
        fb.record_interaction("Q3", "w3", "A3")

        recent = fb.get_recent_interactions(limit=2)
        assert len(recent) == 2
        assert recent[0]["query"] == "Q3"
        assert recent[1]["query"] == "Q2"

    def test_respects_limit(self, feedback_file):
        fb = FeedbackLoop(feedback_file=feedback_file)
        for i in range(5):
            fb.record_interaction(f"Q{i}", "w", "A")

        recent = fb.get_recent_interactions(limit=3)
        assert len(recent) == 3


class TestFeedbackFileCreation:
    def test_creates_parent_directory(self, temp_dir):
        nested = temp_dir / "nested" / "dir" / "feedback.jsonl"
        fb = FeedbackLoop(feedback_file=nested)
        assert nested.parent.exists()
        fb.record_interaction("Q", "w", "A")
        assert nested.exists()

    def test_default_feedback_file(self):
        fb = FeedbackLoop()
        assert fb._feedback_file == Path("data/feedback/feedback.jsonl")
