"""Offline tests for clarifying questions."""

import json
from unittest.mock import MagicMock

import pytest

from src.pipeline.clarification import clarifying_question
from src.pipeline.edition_scope import AMBIGUOUS_EDITION_ANSWER
from src.pipeline.rag_pipeline import RAGPipeline
from src.pipeline.season_catalog import SeasonCatalog
from src.utils.paths import config_path

_CONFIG = {
    "series": {
        "seasons": {
            1: {"pages": ["Season 1"], "label": "Event A, 2020"},
            2: {"pages": ["Season 2"]},
        },
        "spin_off_terms": ["the quiz"],
    }
}
_CATALOG = SeasonCatalog.from_config(_CONFIG)


@pytest.mark.parametrize(
    "question",
    [
        "Who won that year's games?",
        "Who won the first one?",
        "Who won the last one?",
        "who won the last one",
        "What happened in the second one?",
        "Who won the previous games?",
        "Who won the last competition?",
        "Who won last year?",
    ],
)
def test_ambiguous_questions_list_the_seasons(question: str) -> None:
    """Unnamed events get a question that lists every season."""
    reply = clarifying_question(question, _CATALOG)
    assert reply is not None
    assert "- Season 1 (Event A, 2020)\n- Season 2\n" in reply


@pytest.mark.parametrize(
    "question",
    [
        "Who won season 1?",
        "Who won the last season?",
        "Was season 2 filmed that year?",
        "Who won the 33rd one?",
        "Who won the 2020 games, the first one?",
        "How does the first game work?",
        "What were the last games they played?",
        "Which game was the first one?",
        "Who was the last one alive?",
        "Who was the first one to die?",
        "Who won the first one of The Quiz?",
        "Who is the main guy?",
    ],
)
def test_clear_questions_are_not_interrupted(question: str) -> None:
    """Named events and other uses of the same words are answered."""
    assert clarifying_question(question, _CATALOG) is None


def test_wiki_without_options_keeps_general_message() -> None:
    """No configured seasons means today's behaviour is unchanged."""
    empty = SeasonCatalog.from_config({})
    assert clarifying_question("Who won that year's games?", empty) == AMBIGUOUS_EDITION_ANSWER
    assert clarifying_question("Who won the first one?", empty) is None


def test_bundled_answerable_questions_are_not_interrupted() -> None:
    """No bundled question that expects an answer is interrupted."""
    rows = [json.loads(line) for line in config_path("eval/squid_game_newcomer.jsonl").read_text("utf-8").splitlines()]
    questions = [row["question"] for row in rows if row["expected_behavior"] == "answer"]
    pairs = [json.loads(line) for line in config_path("eval/squid_game_paired.jsonl").read_text("utf-8").splitlines()]
    questions += [pair["specific_question"] for pair in pairs]
    questions += [pair["vague_question"] for pair in pairs if pair["id"] != "pair_33rd"]
    assert [question for question in questions if clarifying_question(question, _CATALOG)] == []


def test_pipeline_flags_clarification_without_calling_the_model() -> None:
    """The pipeline asks before retrieval and marks the result."""
    store, llm = MagicMock(), MagicMock()
    result = RAGPipeline(llm=llm, vector_store=store, config=_CONFIG).query("w", "Who won the first one?")
    assert result["needs_clarification"] is True
    assert result["answer"].startswith("Which one do you mean?")
    store.query.assert_not_called()
    llm.generate_with_sources.assert_not_called()
