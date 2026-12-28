"""Offline tests for retrieval-mode selection, rewrite, and evidence handling."""

from unittest.mock import MagicMock

from src.pipeline.query_retrieval import build_retrieval_queries, retrieve_with_retry
from src.pipeline.rag_pipeline import RAGPipeline
from src.retrieval.evidence import (
    INSUFFICIENT_EVIDENCE_ANSWER,
    WEAK_EVIDENCE_NOTE,
    is_underspecified,
    retrieval_is_weak,
)
from src.retrieval.query_rewriter import QueryRewriter, is_usable_rewrite


def _chunk(text: str, title: str = "Page") -> dict:
    """Build a retrieval chunk dict for tests.

    Args:
        text: Chunk body.
        title: Page title stored in metadata.

    Returns:
        Chunk dict matching retriever output.
    """
    return {
        "text": text,
        "metadata": {"page_title": title, "page_url": "https://example.test/wiki", "chunk_index": 0},
        "distance": 0.2,
    }


def _offline_config(**overrides: object) -> dict:
    """Return a pipeline config that disables live-only extras unless overridden.

    Args:
        **overrides: Nested keys merged into the base config.

    Returns:
        Configuration dict for ``RAGPipeline``.
    """
    config: dict = {
        "retrieval": {"mode": "vector", "top_k": 5, "max_distance": None, "max_context_tokens": 4000},
        "advanced_retrieval": {
            "query_transformation": {"enabled": False, "hyde_enabled": False, "expansion_count": 3},
            "query_rewrite": {"enabled": True, "retry_on_weak": True},
            "reranking": {"enabled": False},
        },
    }
    config.update(overrides)
    return config


class TestUnderspecifiedDetection:
    def test_short_question_is_underspecified(self) -> None:
        assert is_underspecified("Who won?")

    def test_main_character_question_is_underspecified(self) -> None:
        assert is_underspecified("Who is the main character?")

    def test_short_named_question_is_specific(self) -> None:
        assert not is_underspecified("Who is Seong Gi-hun?")

    def test_pronoun_follow_up_is_underspecified(self) -> None:
        assert is_underspecified("What happened to him after the last challenge ended?")

    def test_detailed_question_is_not_underspecified(self) -> None:
        query = "Which contestant number did Seong Gi-hun wear during the first squid game season?"
        assert not is_underspecified(query)


class TestWeakEvidence:
    def test_empty_chunks_are_weak(self) -> None:
        assert retrieval_is_weak("Who is Gi-hun?", [])

    def test_unrelated_chunks_are_weak(self) -> None:
        chunks = [_chunk("The cafeteria served rice and soup.", title="Cafeteria")]
        assert retrieval_is_weak("Who is Seong Gi-hun?", chunks)

    def test_overlapping_chunks_are_not_weak(self) -> None:
        chunks = [_chunk("Seong Gi-hun is player 456.", title="Seong Gi-hun")]
        assert not retrieval_is_weak("Who is Seong Gi-hun?", chunks)


class TestQueryRewriter:
    def test_rewrite_returns_cleaned_query(self) -> None:
        llm = MagicMock()
        llm.generate.return_value = 'Search query: "Seong Gi-hun player 456"'
        rewriter = QueryRewriter(llm)
        assert rewriter.rewrite("Who is he?") == "Seong Gi-hun player 456"

    def test_rewrite_falls_back_on_llm_error(self) -> None:
        llm = MagicMock()
        llm.generate.side_effect = RuntimeError("offline")
        rewriter = QueryRewriter(llm)
        assert rewriter.rewrite("Who won?") == "Who won?"

    def test_rewrite_rejects_quoted_json_fragments(self) -> None:
        llm = MagicMock()
        llm.generate.return_value = "'Seong Gi-hun profile\", \"South Korean actor Seong Gi-hun biog'"
        rewriter = QueryRewriter(llm)
        assert rewriter.rewrite("Who is the main character?") == "Who is the main character?"

    def test_rewrite_rejects_placeholders(self) -> None:
        llm = MagicMock()
        llm.generate.return_value = "Main character role in [Title of Work]"
        rewriter = QueryRewriter(llm)
        assert rewriter.rewrite("Who is the main character?") == "Who is the main character?"

    def test_rewrite_rejects_empty_output(self) -> None:
        llm = MagicMock()
        llm.generate.return_value = "   "
        rewriter = QueryRewriter(llm)
        assert rewriter.rewrite("Who won?") == "Who won?"

    def test_usable_rewrite_accepts_plain_search_text(self) -> None:
        assert is_usable_rewrite("Seong Gi-hun player 456 protagonist")
        assert not is_usable_rewrite("")
        assert not is_usable_rewrite('{"query": "Gi-hun"}')


class TestRetrievalQueries:
    def test_underspecified_question_adds_rewrite(self) -> None:
        llm = MagicMock()
        llm.generate.return_value = "Squid Game winner and surviving players"
        rewriter = QueryRewriter(llm)
        queries, rewritten = build_retrieval_queries(
            question="Who survived?",
            rewriter=rewriter,
            transformer=None,
            enable_expansion=False,
            enable_hyde=False,
            expansion_count=3,
            rewrite_underspecified=True,
        )
        assert rewritten
        assert queries[0] == "Who survived?"
        assert "Squid Game winner and surviving players" in queries
        llm.generate.assert_called_once()

    def test_specified_question_skips_rewrite(self) -> None:
        llm = MagicMock()
        rewriter = QueryRewriter(llm)
        question = "Which contestant number did Seong Gi-hun wear during the first squid game season?"
        queries, rewritten = build_retrieval_queries(
            question=question,
            rewriter=rewriter,
            transformer=None,
            enable_expansion=False,
            enable_hyde=False,
            expansion_count=3,
            rewrite_underspecified=True,
        )
        assert not rewritten
        assert queries == [question]
        llm.generate.assert_not_called()

    def test_short_named_question_skips_rewrite(self) -> None:
        llm = MagicMock()
        rewriter = QueryRewriter(llm)
        question = "Who is Seong Gi-hun?"
        queries, rewritten = build_retrieval_queries(
            question=question,
            rewriter=rewriter,
            transformer=None,
            enable_expansion=False,
            enable_hyde=False,
            expansion_count=3,
            rewrite_underspecified=True,
        )
        assert not rewritten
        assert queries == [question]
        llm.generate.assert_not_called()


class TestWeakRetry:
    def test_weak_retrieval_retries_once(self) -> None:
        retriever = MagicMock()
        retriever.retrieve.side_effect = [
            [_chunk("Unrelated cafeteria menu.", title="Cafeteria")],
            [_chunk("Seong Gi-hun is the protagonist.", title="Seong Gi-hun")],
        ]
        llm = MagicMock()
        llm.generate.return_value = "Seong Gi-hun protagonist"
        rewriter = QueryRewriter(llm)

        chunks, retried = retrieve_with_retry(
            retriever=retriever,
            wiki_id="squid-game",
            question="Who is the main character?",
            queries=["Who is the main character?"],
            top_k=5,
            rewriter=rewriter,
            already_rewritten=False,
            retry_on_weak=True,
        )

        assert retried
        assert retriever.retrieve.call_count == 2
        assert retriever.retrieve.call_args_list[0].args[0] == "squid-game"
        assert retriever.retrieve.call_args_list[1].args[0] == "squid-game"
        titles = {chunk["metadata"]["page_title"] for chunk in chunks}
        assert "Seong Gi-hun" in titles

    def test_specific_question_retry_does_not_rewrite(self) -> None:
        retriever = MagicMock()
        retriever.retrieve.return_value = [_chunk("Unrelated cafeteria menu.", title="Cafeteria")]
        llm = MagicMock()
        rewriter = QueryRewriter(llm)

        chunks, retried = retrieve_with_retry(
            retriever=retriever,
            wiki_id="squid-game",
            question="Who is Seong Gi-hun?",
            queries=["Who is Seong Gi-hun?"],
            top_k=5,
            rewriter=rewriter,
            already_rewritten=False,
            retry_on_weak=True,
        )

        assert not retried
        assert retriever.retrieve.call_count == 1
        llm.generate.assert_not_called()
        assert chunks[0]["metadata"]["page_title"] == "Cafeteria"


class TestRAGPipelineEvidence:
    def _pipeline(self, vector_store: MagicMock, llm: MagicMock, config: dict | None = None) -> RAGPipeline:
        return RAGPipeline(
            llm=llm,
            vector_store=vector_store,
            retrieval_mode="vector",
            config=config or _offline_config(),
        )

    def test_empty_retrieval_does_not_generate(self) -> None:
        vector_store = MagicMock()
        vector_store.query.return_value = []
        llm = MagicMock()
        llm.generate.return_value = "Seong Gi-hun player 456"
        pipeline = self._pipeline(vector_store, llm)

        result = pipeline.query("squid-game", "Who won?")

        assert result["answer"] == INSUFFICIENT_EVIDENCE_ANSWER
        assert result["sources"] == []
        assert result["evidence_quality"] == "empty"
        llm.generate_with_sources.assert_not_called()
        assert vector_store.query.call_args.kwargs["wiki_id"] == "squid-game"

    def test_weak_evidence_marks_prompt(self) -> None:
        vector_store = MagicMock()
        vector_store.query.return_value = [_chunk("The cafeteria served rice and soup.", title="Cafeteria")]
        llm = MagicMock()
        llm.generate.return_value = "cafeteria rice soup menu"
        llm.generate_with_sources.return_value = {"response": "Partial answer", "usage": {}}
        pipeline = self._pipeline(vector_store, llm)

        result = pipeline.query(
            "squid-game",
            "Which contestant number did Seong Gi-hun wear during the first squid game season?",
        )

        assert result["evidence_quality"] == "weak"
        prompt = llm.generate_with_sources.call_args.kwargs["prompt"]
        system_prompt = llm.generate_with_sources.call_args.kwargs["system_prompt"]
        assert WEAK_EVIDENCE_NOTE in prompt
        assert "insufficient" in system_prompt.lower()
        assert "Do not invent" in system_prompt

    def test_ok_evidence_prompt_asks_for_direct_answer(self) -> None:
        vector_store = MagicMock()
        vector_store.query.return_value = [
            _chunk("Seong Gi-hun is the protagonist and Player 456.", title="Seong Gi-hun")
        ]
        llm = MagicMock()
        llm.generate_with_sources.return_value = {"response": "Seong Gi-hun is Player 456.", "usage": {}}
        pipeline = self._pipeline(vector_store, llm)

        pipeline.query("squid-game", "Who is Seong Gi-hun?")

        prompt = llm.generate_with_sources.call_args.kwargs["prompt"]
        system_prompt = llm.generate_with_sources.call_args.kwargs["system_prompt"]
        assert "first sentence" in prompt.lower() or "first sentence" in system_prompt.lower()
        assert "trivia" in system_prompt.lower()
        assert "hedge" in system_prompt.lower()
        llm.generate_with_sources.assert_called_once()

    def test_pipeline_honors_hybrid_config_mode(self) -> None:
        vector_store = MagicMock()
        llm = MagicMock()
        config = _offline_config()
        config["retrieval"]["mode"] = "hybrid"
        pipeline = RAGPipeline(llm=llm, vector_store=vector_store, config=config)
        assert pipeline._retrieval_mode == "hybrid"
