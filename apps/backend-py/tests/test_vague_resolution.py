"""Offline tests for vague-question entity resolution."""

from unittest.mock import MagicMock

from src.pipeline.query_retrieval import build_retrieval_queries
from src.pipeline.rag_pipeline import RAGPipeline
from src.pipeline.subpage_parents import parent_titles_from_subpages
from src.pipeline.vague_resolution import evidence_page_titles, resolve_vague_retrieval
from src.retrieval.evidence import retrieval_is_weak
from src.retrieval.lexical_expand import lexical_retrieval_terms
from src.retrieval.query_rewriter import QueryRewriter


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


class TestEvidenceTitles:
    def test_collects_unique_titles_in_order(self) -> None:
        chunks = [
            _chunk("Gi-hun is the protagonist.", "Seong Gi-hun"),
            _chunk("More Gi-hun.", "Seong Gi-hun", chunk_index=1),
            _chunk("Sae-byeok defected.", "Kang Sae-byeok"),
        ]
        assert evidence_page_titles(chunks) == ["Seong Gi-hun", "Kang Sae-byeok"]

    def test_filters_titles_without_query_overlap(self) -> None:
        chunks = [
            _chunk("A numbered contestant.", "Player 246 (33rd Squid Game)"),
            _chunk("Seong Gi-hun is the protagonist.", "Seong Gi-hun"),
        ]
        titles = evidence_page_titles(
            chunks,
            question="Who is the main character?",
            extra_terms=["protagonist"],
        )
        assert titles == ["Seong Gi-hun"]

    def test_title_follow_up_keeps_first_game_page(self) -> None:
        retriever = MagicMock()
        retriever.retrieve.return_value = [_chunk("Cho Sang-woo history.", "Cho Sang-woo")]
        first_pass = [
            _chunk("Contestant background.", "Cho Sang-woo/History"),
            _chunk("Players freeze on red light.", "Red Light, Green Light (game)"),
        ]

        resolved = resolve_vague_retrieval(
            retriever=retriever,
            wiki_id="squid-game",
            question="How does the first game work?",
            chunks=first_pass,
            top_k=5,
            rewriter=None,
        )

        titles = [chunk["metadata"]["page_title"] for chunk in resolved]
        assert "Red Light, Green Light (game)" in titles
        retriever.retrieve.assert_not_called()


class TestLexicalExpansion:
    def test_main_character_expands_to_protagonist(self) -> None:
        assert lexical_retrieval_terms("Who is the main character?") == ["protagonist"]

    def test_remaining_vague_misses_use_wiki_attested_terms(self) -> None:
        assert lexical_retrieval_terms("Who is the girl who defected?") == ["defector"]
        assert lexical_retrieval_terms("Who was the old man?") == ["old man"]
        assert lexical_retrieval_terms("Who was the loud woman in the games?") == ["obnoxious"]
        assert lexical_retrieval_terms("Who is the masked guy in charge?") == ["Front Man"]
        assert lexical_retrieval_terms("Who won that year's games?") == ["Squid Games winner"]

    def test_specific_question_has_no_lexical_terms_needed(self) -> None:
        llm = MagicMock()
        queries, rewritten = build_retrieval_queries(
            question="Who is Seong Gi-hun?",
            rewriter=QueryRewriter(llm),
            transformer=None,
            enable_expansion=False,
            enable_hyde=False,
            expansion_count=3,
            rewrite_underspecified=True,
        )
        assert queries == ["Who is Seong Gi-hun?"]
        assert not rewritten
        llm.generate.assert_not_called()

    def test_underspecified_question_adds_lexical_terms(self) -> None:
        llm = MagicMock()
        llm.generate.return_value = "protagonist of the series"
        queries, rewritten = build_retrieval_queries(
            question="Who is the main character?",
            rewriter=QueryRewriter(llm),
            transformer=None,
            enable_expansion=False,
            enable_hyde=False,
            expansion_count=3,
            rewrite_underspecified=True,
        )
        assert rewritten
        assert queries == ["protagonist"]
        llm.generate.assert_not_called()


class TestResolveVagueRetrieval:
    def test_underspecified_question_retrieves_evidence_titles(self) -> None:
        retriever = MagicMock()
        retriever.retrieve.return_value = [_chunk("Seong Gi-hun is Player 456.", "Seong Gi-hun")]
        llm = MagicMock()
        llm.generate.return_value = "Seong Gi-hun protagonist Player 456"
        rewriter = QueryRewriter(llm)
        first_pass = [_chunk("Seong Gi-hun is the protagonist.", "Seong Gi-hun")]

        resolved = resolve_vague_retrieval(
            retriever=retriever,
            wiki_id="squid-game",
            question="Who is the main character?",
            chunks=first_pass,
            top_k=5,
            rewriter=rewriter,
        )

        assert retriever.retrieve.call_count >= 1
        for call in retriever.retrieve.call_args_list:
            assert call.args[0] == "squid-game"
        titles = {chunk["metadata"]["page_title"] for chunk in resolved}
        assert "Seong Gi-hun" in titles
        assert resolved[0]["metadata"]["page_title"] == "Seong Gi-hun"
        prompt = llm.generate.call_args.kwargs["prompt"]
        assert "Seong Gi-hun" in prompt
        assert "Who is the main character?" in prompt

    def test_specific_question_skips_resolution(self) -> None:
        retriever = MagicMock()
        llm = MagicMock()
        rewriter = QueryRewriter(llm)
        first_pass = [_chunk("Seong Gi-hun is Player 456.", "Seong Gi-hun")]

        resolved = resolve_vague_retrieval(
            retriever=retriever,
            wiki_id="squid-game",
            question="Who is Seong Gi-hun?",
            chunks=first_pass,
            top_k=5,
            rewriter=rewriter,
        )

        assert resolved == first_pass
        retriever.retrieve.assert_not_called()
        llm.generate.assert_not_called()

    def test_constrained_rewrite_falls_back_when_unusable(self) -> None:
        llm = MagicMock()
        llm.generate.return_value = "Main character role in [Title of Work]"
        rewriter = QueryRewriter(llm)
        assert rewriter.rewrite_with_evidence("Who is the main character?", ["Seong Gi-hun"]) == (
            "Who is the main character?"
        )

    def test_history_subpage_promotes_parent_within_wiki(self) -> None:
        retriever = MagicMock()
        retriever.retrieve.return_value = [_chunk("Hwang In-ho is the Front Man.", "Hwang In-ho")]
        first_pass = [_chunk("Hwang In-ho served as the Front Man.", "Hwang In-ho/History")]

        resolved = resolve_vague_retrieval(
            retriever=retriever,
            wiki_id="squid-game",
            question="Who is the masked guy in charge?",
            chunks=first_pass,
            top_k=5,
            rewriter=None,
        )

        assert retriever.retrieve.call_count >= 1
        for call in retriever.retrieve.call_args_list:
            assert call.args[0] == "squid-game"
        assert resolved[0]["metadata"]["page_title"] == "Hwang In-ho"

    def test_generic_subpage_overlap_does_not_promote_parent(self) -> None:
        chunks = [_chunk("The game continued after the vote.", "Cho Sang-woo/History")]
        assert parent_titles_from_subpages(chunks, extra_terms=["first game rules"]) == []


class TestLexicalWeakEvidence:
    def test_lexical_expansion_overlap_is_not_weak(self) -> None:
        chunks = [_chunk("Kang Sae-byeok is a North Korean defector.", "Kang Sae-byeok")]
        assert not retrieval_is_weak("Who is the girl who defected?", chunks)


class TestPipelineVagueResolution:
    def test_pipeline_resolves_main_character_within_wiki(self) -> None:
        vector_store = MagicMock()
        vector_store.query.return_value = [_chunk("Seong Gi-hun is the protagonist and Player 456.", "Seong Gi-hun")]
        llm = MagicMock()
        llm.generate.return_value = "Seong Gi-hun protagonist"
        llm.generate_with_sources.return_value = {
            "response": "Seong Gi-hun is the protagonist.",
            "usage": {},
        }
        pipeline = RAGPipeline(
            llm=llm,
            vector_store=vector_store,
            retrieval_mode="vector",
            config=_offline_config(),
        )

        result = pipeline.query("squid-game", "Who is the main character?")

        assert result["sources"]
        assert result["sources"][0]["page_title"] == "Seong Gi-hun"
        for call in vector_store.query.call_args_list:
            assert call.kwargs["wiki_id"] == "squid-game"
        assert vector_store.query.call_count >= 2
