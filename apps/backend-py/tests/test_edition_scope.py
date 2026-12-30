"""Offline tests for edition-aware retrieval and ambiguous year questions."""

from unittest.mock import MagicMock

from src.pipeline.edition_scope import (
    AMBIGUOUS_EDITION_ANSWER,
    edition_retrieval_queries,
    is_ambiguous_edition_question,
    named_editions,
    prefer_named_edition_chunks,
    question_targets_edition,
)
from src.pipeline.rag_pipeline import RAGPipeline
from src.pipeline.year_scope import prefer_year_competition_chunks, year_retrieval_queries


def _chunk(text: str, title: str, chunk_index: int = 0) -> dict:
    """Build a retrieval chunk dict for tests.

    Args:
        text: Chunk body.
        title: Page title stored in metadata.
        chunk_index: Chunk index stored in metadata.

    Returns:
        Chunk dict matching retriever output.
    """
    return {
        "text": text,
        "metadata": {
            "page_title": title,
            "page_url": "https://example.test/wiki",
            "chunk_index": chunk_index,
        },
        "distance": 0.2,
    }


def _offline_config() -> dict:
    """Return a pipeline config that disables live-only extras.

    Returns:
        Configuration dict for ``RAGPipeline``.
    """
    return {
        "retrieval": {"mode": "vector", "top_k": 5, "max_distance": None, "max_context_tokens": 4000},
        "advanced_retrieval": {
            "query_transformation": {"enabled": False, "hyde_enabled": False, "expansion_count": 3},
            "query_rewrite": {"enabled": True, "retry_on_weak": True},
            "reranking": {"enabled": False},
        },
    }


class TestNamedEditions:
    def test_extracts_ordinals_from_the_question(self) -> None:
        assert named_editions("What games were played in the 33rd Squid Game?") == ["33rd"]
        assert named_editions("How did the 33rd Squid Game differ from the 37th Squid Game?") == [
            "33rd",
            "37th",
        ]

    def test_retrieval_queries_use_the_named_edition_only(self) -> None:
        queries = edition_retrieval_queries("Who won the 37th Squid Game?")
        assert queries == ["37th Squid Game competition"]
        assert "33rd Squid Game competition" not in queries

    def test_ordinals_in_season_questions_are_not_editions(self) -> None:
        for question in (
            "Who won the 2nd season?",
            "What happens in the 2nd and 3rd seasons?",
            "What were the 2nd season games?",
            "Who won the 2nd Squid Game season?",
            "Who won the 2nd Squid Games season?",
            "Who was the 1st player to die in the 2nd Squid Game season?",
            "Who was the 2nd player to die in season 1?",
            "What was the 3rd game in S2?",
        ):
            assert named_editions(question) == [], question
            assert edition_retrieval_queries(question) == [], question

    def test_named_games_stay_editions_beside_a_season(self) -> None:
        for question, expected in (
            ("Is the 37th Squid Game shown in season 2?", ["37th"]),
            ("Which season shows the 33rd?", ["33rd"]),
            ("Was the 3rd Squid Game before season 1?", ["3rd"]),
            ("Which season is the 28th from?", ["28th"]),
            ("Which season shows the 33rd and 37th games?", ["33rd", "37th"]),
            ("How did the 33rd differ from the 37th Squid Game in season 2?", ["33rd", "37th"]),
            ("Who won the 33rd Squid Game season?", ["33rd"]),
            ("Who won the 33rd Squid Games season?", ["33rd"]),
            ("Who won the 33rd season?", ["33rd"]),
            ("How does season 2 differ from the 33rd?", ["33rd"]),
            ("Which was better, the 33rd or 2nd season?", ["33rd"]),
            ("What happened in the 33rd and 37th seasons?", ["33rd", "37th"]),
            ("Is the 2nd season about the 37th Squid Game?", ["37th"]),
        ):
            assert named_editions(question) == expected, question

    def test_comparison_queries_include_both_named_editions(self) -> None:
        queries = edition_retrieval_queries("How did the 33rd Squid Game differ from the 37th Squid Game?")
        assert "33rd Squid Game competition" in queries
        assert "37th Squid Game competition" in queries

    def test_character_question_that_mentions_an_edition_is_not_retargeted(self) -> None:
        question = "Who is Seong Gi-hun and what player number did he wear in the 33rd Squid Game?"
        assert named_editions(question) == ["33rd"]
        assert not question_targets_edition(question)
        assert edition_retrieval_queries(question) == []

    def test_year_queries_do_not_inject_an_edition_number(self) -> None:
        queries = year_retrieval_queries("How did the 2020 Squid Games differ from the 2024 Squid Games?")
        assert queries == ["2020 Squid Game competition", "2024 Squid Game competition"]
        assert all("33rd" not in query and "37th" not in query for query in queries)


class TestAmbiguousYear:
    def test_that_year_without_edition_is_ambiguous(self) -> None:
        assert is_ambiguous_edition_question("Who won that year's games?")
        assert is_ambiguous_edition_question("What games were played that year?")

    def test_named_edition_or_year_is_not_ambiguous(self) -> None:
        assert not is_ambiguous_edition_question("Who won the 33rd Squid Game that year?")
        assert not is_ambiguous_edition_question("Who won the 2020 Squid Games?")
        assert not is_ambiguous_edition_question("Who is Seong Gi-hun?")


class TestPreferNamedEdition:
    def test_named_edition_outranks_a_different_edition(self) -> None:
        chunks = [
            _chunk("The 37th Squid Game was held in 2024.", "37th Squid Game"),
            _chunk("The 33rd Squid Game was held in 2020.", "33rd Squid Game"),
            _chunk("A contestant page.", "Player 034 (37th Squid Game)"),
        ]
        ordered = prefer_named_edition_chunks(
            "What games were played in the 33rd Squid Game?",
            chunks,
            top_k=3,
        )
        titles = [chunk["metadata"]["page_title"] for chunk in ordered]
        assert titles[0] == "33rd Squid Game"
        assert titles.index("33rd Squid Game") < titles.index("37th Squid Game")
        assert titles.index("33rd Squid Game") < titles.index("Player 034 (37th Squid Game)")

    def test_year_question_prefers_edition_page_containing_that_year(self) -> None:
        chunks = [
            _chunk("General overview of the Squid Games.", "Squid Games"),
            _chunk("The 37th Squid Game was held in 2024.", "37th Squid Game"),
            _chunk("The 33rd Squid Game was held in 2020.", "33rd Squid Game"),
        ]
        ordered = prefer_year_competition_chunks(
            "What games were played in the 2020 Squid Games?",
            chunks,
            top_k=3,
        )
        titles = [chunk["metadata"]["page_title"] for chunk in ordered]
        assert titles[0] == "33rd Squid Game"


class TestAmbiguousPipeline:
    def test_that_year_returns_clarifying_answer_without_generation(self) -> None:
        vector_store = MagicMock()
        llm = MagicMock()
        pipeline = RAGPipeline(
            llm=llm,
            vector_store=vector_store,
            retrieval_mode="vector",
            config=_offline_config(),
        )

        result = pipeline.query("squid-game", "Who won that year's games?")

        assert result["answer"] == AMBIGUOUS_EDITION_ANSWER
        assert result["sources"] == []
        llm.generate_with_sources.assert_not_called()
        vector_store.query.assert_not_called()

    def test_named_edition_query_stays_on_requested_wiki(self) -> None:
        vector_store = MagicMock()
        vector_store.query.return_value = [_chunk("The 33rd Squid Game was won by Seong Gi-hun.", "33rd Squid Game")]
        llm = MagicMock()
        llm.generate_with_sources.return_value = {
            "response": "Seong Gi-hun won the 33rd Squid Game.",
            "usage": {},
        }
        pipeline = RAGPipeline(
            llm=llm,
            vector_store=vector_store,
            retrieval_mode="vector",
            config=_offline_config(),
        )

        pipeline.query("squid-game", "Who won the 33rd Squid Game?")

        assert vector_store.query.call_args.kwargs["wiki_id"] == "squid-game"
        prompt = llm.generate_with_sources.call_args.kwargs["prompt"]
        assert "named edition" in prompt.lower() or "numbered edition" in prompt.lower()
