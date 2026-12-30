"""Offline tests for season-aware retrieval."""

from typing import Any
from unittest.mock import MagicMock

import pytest

from src.pipeline.query_retrieval import build_retrieval_queries
from src.pipeline.rag_pipeline import RAGPipeline
from src.pipeline.season_catalog import SeasonCatalog, named_seasons
from src.pipeline.season_scope import SpinOffFilter, prefer_season_chunks, season_prompt_note, season_queries

_CONFIG = {
    "series": {
        "seasons": {
            1: {"pages": ["Season 1", "Event A"], "note": "Season 1 shows Event A."},
            2: {"pages": ["Season 2", "Event B"], "note": "Season 2 shows Event B.", "ends_before_winner": True},
        },
        "spin_off_terms": ["the quiz"],
        "spin_off_titles": ["The Quiz"],
    }
}


def _chunk(title: str, index: int = 0) -> dict[str, Any]:
    """Build a chunk.

    Args:
        title: Page title.
        index: Chunk index.

    Returns:
        Chunk dict.
    """
    return {"text": f"{title} text {index}", "metadata": {"page_title": title, "chunk_index": index}, "distance": 0.1}


def _titles(chunks: list[dict[str, Any]]) -> list[str]:
    """Return page titles.

    Args:
        chunks: Chunk dicts.

    Returns:
        Titles in order.
    """
    return [chunk["metadata"]["page_title"] for chunk in chunks]


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("who won season 2", [2]),
        ("Who won season two?", [2]),
        ("the second season", [2]),
        ("the 2nd season", [2]),
        ("who dies in S2?", [2]),
        ("the final season", [3]),
        ("seasons 1 and 2", [1, 2]),
        ("compare the second season with season 1", [2, 1]),
        ("the 2nd and 3rd seasons", [2, 3]),
        ("the 1st and 2nd season", [1, 2]),
        ("the first, second, and third seasons", [1, 2, 3]),
        ("who won the 2nd squid game season", [2]),
        ("the 1st and 2nd Squid Game seasons", [1, 2]),
        ("the 1st or the 2nd season", [1, 2]),
        ("the 1st & 2nd season", [1, 2]),
        ("the 1st, 2nd seasons", [1, 2]),
        ("what came first, the second season or the third season", [2, 3]),
        ("what came first, the second or third season", [2, 3]),
        ("what came first, the second or third seasons", [2, 3]),
        ("who died first, second season", [2]),
        ("the 1st, 2nd and 3rd season", [1, 2, 3]),
        ("the first, second, and third season", [1, 2, 3]),
        ("the 1st, 2nd & 3rd Squid Game season", [1, 2, 3]),
        ("the 1st, 2nd, and the 3rd season", [1, 2, 3]),
        ("the first, second and the third season", [1, 2, 3]),
        ("what came first, the second and third season", [2, 3]),
        ("what came first, the second and the third season", [2, 3]),
        ("which came first, second or third season", [2, 3]),
        ("who won the 2nd squid games season", [2]),
        ("the 1st and 2nd Squid Games seasons", [1, 2]),
        ("the second TV show season", [2]),
        ("the second series season", [2]),
        ("the 33rd season", []),
        ("what was the 2nd game season #1", []),
        ("what was the 2nd game season 1", [1]),
        ("the 2nd game of season 1", [1]),
        ("which season shows the 33rd", []),
        ("who won in 2020", []),
        ("who is player 2", []),
        ("the first game", []),
    ],
)
def test_named_seasons(question: str, expected: list[int]) -> None:
    """Season references are read in every common wording."""
    assert named_seasons(question, latest=3) == expected


def test_requested_handles_spin_off_missing_season_and_no_catalog() -> None:
    """Spin-off questions are left alone and unknown seasons use the latest."""
    catalog = SeasonCatalog.from_config(_CONFIG)
    assert [season.number for season in catalog.requested("who won season 1")] == [1]
    assert [season.number for season in catalog.requested("is there a season 9")] == [2]
    assert catalog.requested("who won season 1 of The Quiz") == []
    assert SeasonCatalog.from_config({}).requested("who won season 1") == []
    assert SeasonCatalog.from_config(None).requested("who won season 1") == []


def test_season_queries_restore_a_dropped_season() -> None:
    """Expanded queries regain the season and complete ones are unchanged."""
    seasons = SeasonCatalog.from_config(_CONFIG).requested("who won season 2")
    assert season_queries(["show winner", "season 2 winner"], seasons) == ["show winner season 2", "season 2 winner"]
    assert season_queries(["show winner"], []) == ["show winner"]


def test_prompt_note_only_when_a_season_is_requested() -> None:
    """The note explains the season and is empty otherwise."""
    seasons = SeasonCatalog.from_config(_CONFIG).requested("season 2")
    assert "Season 2 shows Event B." in season_prompt_note(seasons)
    assert "No one has won by the end of season 2" in season_prompt_note(seasons)
    assert "No one has won" not in season_prompt_note(SeasonCatalog.from_config(_CONFIG).requested("season 1"))
    assert season_prompt_note([]) == ""


def test_spin_off_filter_refills_results() -> None:
    """Spin-off pages are replaced by the next results."""
    pages = [_chunk("Quiz 1 (The Quiz)"), _chunk("A"), _chunk("B"), _chunk("C")]
    inner = MagicMock()
    inner.retrieve.side_effect = lambda wiki_id, query, top_k=None: pages[: top_k or 2]
    assert _titles(SpinOffFilter(inner, ("The Quiz",), 2).retrieve("w", "q", top_k=2)) == ["A", "B"]


def test_prefer_season_chunks_puts_openings_first() -> None:
    """Season page openings lead, without duplicates, within the limit."""
    seasons = SeasonCatalog.from_config(_CONFIG).requested("season 1")
    pages = [_chunk("Event A", 1), _chunk("Event A"), _chunk("Season 1")]
    result = prefer_season_chunks(seasons, pages, [_chunk("X"), _chunk("Season 1"), _chunk("Y")], top_k=3)
    assert _titles(result) == ["Season 1", "Event A", "X"]


@pytest.mark.parametrize(
    ("question", "scoped"),
    [
        ("who won season 2", True),
        ("Who won the 2nd season?", True),
        ("Who was the 1st player to die in season 2?", True),
        ("Who won the 2nd Squid Game season?", True),
        ("What happens in the 1st and 2nd seasons?", True),
        ("who won season 2 of The Quiz", False),
        ("Who won the 2nd season of The Quiz?", False),
    ],
)
def test_pipeline_scopes_only_main_series_questions(question: str, scoped: bool) -> None:
    """The pipeline adds season pages and the note only for the main series."""
    store, llm = MagicMock(), MagicMock()
    store.query.return_value = [_chunk("Quiz 2 (The Quiz)"), _chunk("Other")]
    store.get_page_chunks.return_value = [_chunk("Season 2"), _chunk("Event B")]
    llm.generate_with_sources.return_value = {"response": "Answer [Source 1]"}
    RAGPipeline(llm=llm, vector_store=store, default_top_k=5, config=_CONFIG).query("w", question)
    prompt = str(llm.generate_with_sources.call_args)
    assert ("Season 2 shows Event B." in prompt) is scoped
    assert ("Event B text" in prompt) is scoped
    assert ("Quiz 2 (The Quiz)" in prompt) is not scoped


def test_lexical_expansion_keeps_the_season() -> None:
    """Expansion of a real season question no longer loses the season."""
    question = "Who won season 1?"
    queries, _ = build_retrieval_queries(question, None, None, False, False, 0, True)
    seasons = SeasonCatalog.from_config(_CONFIG).requested(question)
    assert queries
    assert all(named_seasons(query, 2) == [1] for query in season_queries(queries, seasons))
