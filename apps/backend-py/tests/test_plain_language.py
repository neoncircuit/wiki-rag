"""Offline tests for plain-language answers."""

from unittest.mock import MagicMock

import pytest

from src.pipeline.plain_language import LIST_NOTE, explain_terms, list_note, load_glossary
from src.pipeline.rag_pipeline import RAGPipeline

_CONFIG = {"glossary": {"Event A": "the 2020 contest", "Warden": "the person in charge"}}


def test_only_terms_used_in_the_answer_are_explained() -> None:
    """Whole-word matches are explained and other terms are left out."""
    text = explain_terms("He won event a. The wardens left.", "Who won?", load_glossary(_CONFIG))
    assert text == "He won event a. The wardens left.\n\nTerms used:\n- Event A: the 2020 contest"


@pytest.mark.parametrize(
    ("answer", "question", "config"),
    [
        ("X won Event A.", "Who won Event A?", _CONFIG),
        ("X won Event A.", "Who won?", None),
        ("X won.", "Who won?", _CONFIG),
    ],
)
def test_answer_is_unchanged_when_nothing_needs_explaining(answer: str, question: str, config: dict | None) -> None:
    """Known terms, missing glossaries and plain answers add nothing."""
    assert explain_terms(answer, question, load_glossary(config)) == answer


@pytest.mark.parametrize(
    "question", ["Who dies in season 3?", "Who survived?", "Which players were eliminated?", "Who was killed?"]
)
def test_list_questions_get_the_completeness_note(question: str) -> None:
    """Questions about several people ask for all supported names."""
    assert list_note(question) == LIST_NOTE


@pytest.mark.parametrize("question", ["Who won season 1?", "Who is Gi-hun?", "What games were played?", "Who made it?"])
def test_single_answer_questions_get_no_list_note(question: str) -> None:
    """Other questions are not told to hedge."""
    assert list_note(question) == ""


def test_prompt_contract() -> None:
    """The prompt carries the list note, and terms are explained in the result."""
    store, llm = MagicMock(), MagicMock()
    store.query.return_value = [
        {"text": "X dies in Event A.", "metadata": {"page_title": "Event A", "chunk_index": 0}, "distance": 0.1}
    ]
    llm.generate_with_sources.return_value = {"response": "X dies in Event A [Source 1]"}
    result = RAGPipeline(llm=llm, vector_store=store, config=_CONFIG).query("w", "Who dies in the story?")
    prompt = llm.generate_with_sources.call_args.kwargs["prompt"]
    assert LIST_NOTE in prompt
    assert "the 2020 contest" not in prompt
    assert "{{" not in prompt
    assert result["answer"].endswith("Terms used:\n- Event A: the 2020 contest")
