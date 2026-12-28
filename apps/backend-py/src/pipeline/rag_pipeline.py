"""End-to-end RAG pipeline.

Combines retrieval with LLM generation to answer natural language
questions against a registered wiki's knowledge base.
"""

from typing import Any

import yaml

from src.indexing.vector_store import VectorStore
from src.llm.base import BaseLLM
from src.pipeline.clarification import clarifying_question
from src.pipeline.edition_scope import (
    edition_prompt_note,
    edition_retrieval_queries,
    named_editions,
    prefer_named_edition_chunks,
    question_targets_edition,
)
from src.pipeline.plain_language import explain_terms, list_note, load_glossary
from src.pipeline.query_retrieval import build_retrieval_queries, retrieve_for_queries, retrieve_with_retry
from src.pipeline.season_catalog import SeasonCatalog
from src.pipeline.season_scope import (
    SpinOffFilter,
    prefer_season_chunks,
    season_prompt_note,
    season_queries,
)
from src.pipeline.vague_resolution import resolve_vague_retrieval
from src.pipeline.year_scope import (
    prefer_year_competition_chunks,
    question_targets_year_competition,
    year_retrieval_queries,
)
from src.retrieval.evidence import (
    INSUFFICIENT_EVIDENCE_ANSWER,
    PARTIAL_EVIDENCE_NOTE,
    WEAK_EVIDENCE_NOTE,
    retrieval_is_weak,
)
from src.retrieval.query_rewriter import QueryRewriter
from src.retrieval.query_transformer import QueryTransformer
from src.retrieval.reranker import LLMReranker
from src.retrieval.retriever import Retriever
from src.utils.logger import get_logger
from src.utils.paths import config_path
from src.utils.token_counter import count_tokens

logger = get_logger(__name__)

_PROMPT_TEMPLATES_PATH = config_path("prompt_templates.yaml")
_MODEL_CONFIG_PATH = config_path("model_config.yaml")

_DEFAULT_SYSTEM_PROMPT = (
    "You are a knowledgeable assistant that answers questions based "
    "only on the provided context from a wiki. "
    "Read each source passage carefully before answering. "
    "State the asked fact in the first sentence. "
    "Do not dump unrelated trivia. Do not hedge when the context contains the answer. "
    "If the answer requires combining information from multiple sources, do so explicitly. "
    "If the context contains partial information, answer what you can and note what is missing. "
    "If the context does not contain enough information to answer the question, say so clearly. "
    "Do not invent names, events, numbers, or plot details that are not in the context. "
    "Always cite your sources by referencing the source numbers [Source N]."
)

_DEFAULT_MAX_CONTEXT_TOKENS = 4000


def _load_prompt_templates() -> dict:
    """Load prompt templates from config/prompt_templates.yaml.

    Returns:
        Dict of template strings.
    """
    try:
        with open(_PROMPT_TEMPLATES_PATH, encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except (FileNotFoundError, yaml.YAMLError):
        return {}


def _load_retrieval_config() -> dict:
    """Load retrieval parameters from model_config.yaml.

    Returns:
        Dict with ``top_k``, ``max_distance``, and ``max_context_tokens``.
    """
    try:
        with open(_MODEL_CONFIG_PATH, encoding="utf-8") as f:
            config = yaml.safe_load(f)
        return config.get("retrieval", {})
    except (FileNotFoundError, yaml.YAMLError):
        return {}


def _load_advanced_config() -> dict:
    """Load advanced retrieval parameters from model_config.yaml.

    Returns:
        Dict with ``reranking`` and ``query_transformation`` settings.
    """
    try:
        with open(_MODEL_CONFIG_PATH, encoding="utf-8") as f:
            config = yaml.safe_load(f)
        return config.get("advanced_retrieval", {})
    except (FileNotFoundError, yaml.YAMLError):
        return {}


class RAGPipeline:
    """End-to-end RAG pipeline: retrieve -> format -> generate.

    Args:
        llm: An LLM provider instance (e.g. ClaudeClient).
        vector_store: The vector store for retrieval.
        default_top_k: Default number of chunks to retrieve.
        max_distance: Maximum distance threshold for retrieved chunks.
            ``None`` disables filtering (recommended for L2 distance).
        max_context_tokens: Token budget for the formatted context
            block.  Chunks that would exceed this budget are dropped
            from the end of the list.
        retrieval_mode: Retrieval mode (``"vector"`` or ``"hybrid"``).
            ``None`` reads the mode from config.
        enable_query_expansion: Enable query expansion via LLM paraphrases.
        enable_hyde: Enable HyDE (hypothetical document embeddings).
        enable_reranking: Enable LLM-based reranking of results.
        top_k_after_rerank: Number of results to keep after reranking.
        feedback_loop: Optional ``FeedbackLoop`` instance for recording
            query-answer interactions and extracting concepts.
        config: Optional configuration dict.  When provided, ``retrieval``
            and ``advanced_retrieval`` sections are read from it instead of
            the global ``model_config.yaml`` file.
    """

    def __init__(
        self,
        llm: BaseLLM,
        vector_store: VectorStore,
        default_top_k: int = 5,
        max_distance: float | None = None,
        max_context_tokens: int = _DEFAULT_MAX_CONTEXT_TOKENS,
        retrieval_mode: str | None = None,
        enable_query_expansion: bool = False,
        enable_hyde: bool = False,
        enable_reranking: bool = False,
        top_k_after_rerank: int = 5,
        feedback_loop: Any | None = None,
        config: dict | None = None,
    ) -> None:
        if config is not None:
            retrieval_config = config.get("retrieval", {})
            advanced_config = config.get("advanced_retrieval", {})
        else:
            retrieval_config = _load_retrieval_config()
            advanced_config = _load_advanced_config()

        effective_top_k = default_top_k or retrieval_config.get("top_k", 5)
        effective_max_distance = max_distance if max_distance is not None else retrieval_config.get("max_distance")
        effective_context_tokens = max_context_tokens or retrieval_config.get(
            "max_context_tokens", _DEFAULT_MAX_CONTEXT_TOKENS
        )
        effective_mode = retrieval_mode or retrieval_config.get("mode", "vector")

        rewrite_config = advanced_config.get("query_rewrite", {})
        effective_query_expansion = enable_query_expansion or advanced_config.get("query_transformation", {}).get(
            "enabled", False
        )
        effective_hyde = enable_hyde or advanced_config.get("query_transformation", {}).get("hyde_enabled", False)
        effective_reranking = enable_reranking or advanced_config.get("reranking", {}).get("enabled", False)
        effective_top_k_after_rerank = top_k_after_rerank or advanced_config.get("reranking", {}).get(
            "top_k_after_rerank", 5
        )
        effective_rewrite = rewrite_config.get("enabled", True)
        effective_retry = rewrite_config.get("retry_on_weak", True)
        self._expansion_count = advanced_config.get("query_transformation", {}).get("expansion_count", 3)

        self._llm = llm
        self._vector_store = vector_store
        self._default_top_k = effective_top_k
        self._season_catalog = SeasonCatalog.from_config(config)
        self._glossary = load_glossary(config)
        self._max_context_tokens = effective_context_tokens
        self._templates = _load_prompt_templates()
        self._query_transformer = None
        self._query_rewriter = None
        self._reranker = None

        if effective_query_expansion or effective_hyde:
            self._query_transformer = QueryTransformer(llm)

        if effective_rewrite or effective_retry:
            self._query_rewriter = QueryRewriter(llm)

        if effective_reranking:
            self._reranker = LLMReranker(llm)

        if effective_mode == "hybrid":
            from src.retrieval.bm25_index import BM25Index
            from src.retrieval.hybrid_retriever import HybridRetriever

            hybrid_config = retrieval_config.get("hybrid", {})
            bm25_index = BM25Index()
            self._retriever = HybridRetriever(
                vector_store,
                bm25_index=bm25_index,
                default_top_k=effective_top_k,
                fetch_multiplier=hybrid_config.get("fetch_multiplier", 3),
                rrf_k=hybrid_config.get("rrf_k", 60),
                vector_weight=hybrid_config.get("vector_weight", 1.0),
                bm25_weight=hybrid_config.get("bm25_weight", 1.0),
                max_distance=effective_max_distance,
            )
        else:
            self._retriever = Retriever(
                vector_store,
                default_top_k=effective_top_k,
                max_distance=effective_max_distance,
            )

        self._enable_query_expansion = effective_query_expansion
        self._enable_hyde = effective_hyde
        self._enable_reranking = effective_reranking
        self._enable_query_rewrite = effective_rewrite
        self._retry_on_weak = effective_retry
        self._top_k_after_rerank = effective_top_k_after_rerank
        self._feedback_loop = feedback_loop
        self._retrieval_mode = effective_mode

        logger.info(
            "RAGPipeline initialised (mode=%s, top_k=%d, max_distance=%s, max_context=%d, "
            "query_exp=%s, hyde=%s, rerank=%s, rewrite=%s, retry_weak=%s)",
            effective_mode,
            effective_top_k,
            "none" if effective_max_distance is None else f"{effective_max_distance:.2f}",
            effective_context_tokens,
            effective_query_expansion,
            effective_hyde,
            effective_reranking,
            effective_rewrite,
            effective_retry,
        )

    def query(
        self,
        wiki_id: str,
        question: str,
        top_k: int | None = None,
        max_tokens: int = 1024,
        temperature: float = 0.3,
    ) -> dict[str, Any]:
        """Answer a question using RAG against a specific wiki.

        Args:
            wiki_id: The wiki slug to query.
            question: Natural language question.
            top_k: Number of chunks to retrieve.  Defaults to the
                pipeline's ``default_top_k``.
            max_tokens: Max response tokens from the LLM.
            temperature: LLM sampling temperature.

        Returns:
            A dict with:
            - ``answer`` (str): The LLM-generated answer.
            - ``sources`` (list[dict]): The retrieved source chunks with
              metadata (``page_title``, ``page_url``, ``distance``).
            - ``usage`` (dict, optional): Token usage from the LLM.
            - ``evidence_quality`` (str): ``empty``, ``weak``, or ``ok``.
            - ``needs_clarification`` (bool, optional): ``True`` when ``answer``
              asks the user which event they mean.
        """
        logger.info("RAG query for wiki '%s': %s", wiki_id, question[:80])

        seasons = [] if named_editions(question) else self._season_catalog.requested(question)
        retriever = self._retriever
        if self._season_catalog.spin_off_titles and not self._season_catalog.names_spin_off(question):
            retriever = SpinOffFilter(retriever, self._season_catalog.spin_off_titles, self._default_top_k)

        clarification = clarifying_question(question, self._season_catalog)
        if clarification:
            logger.info("Ambiguous question for wiki '%s'; asking which event is meant", wiki_id)
            return {
                "answer": clarification,
                "needs_clarification": True,
                "sources": [],
                "evidence_quality": "empty",
                "retrieval_retried": False,
            }

        queries, rewritten = build_retrieval_queries(
            question=question,
            rewriter=self._query_rewriter,
            transformer=self._query_transformer,
            enable_expansion=self._enable_query_expansion,
            enable_hyde=self._enable_hyde,
            expansion_count=self._expansion_count,
            rewrite_underspecified=self._enable_query_rewrite,
        )
        queries = season_queries(queries, seasons)
        for edition_query in edition_retrieval_queries(question) + year_retrieval_queries(question):
            if edition_query not in queries:
                queries.append(edition_query)
        chunks, retried = retrieve_with_retry(
            retriever=retriever,
            wiki_id=wiki_id,
            question=question,
            queries=queries,
            top_k=top_k,
            rewriter=self._query_rewriter,
            already_rewritten=rewritten,
            retry_on_weak=self._retry_on_weak,
        )
        chunks = resolve_vague_retrieval(
            retriever=retriever,
            wiki_id=wiki_id,
            question=question,
            chunks=chunks,
            top_k=top_k,
            rewriter=self._query_rewriter,
        )
        scope_queries = edition_retrieval_queries(question) + year_retrieval_queries(question)
        if scope_queries:
            edition_chunks = retrieve_for_queries(retriever, wiki_id, scope_queries, top_k)
            merged_chunks: list[dict[str, Any]] = []
            seen_chunks: set[str] = set()
            for chunk in edition_chunks + chunks:
                metadata = chunk.get("metadata") or {}
                key = f"{metadata.get('page_title', '')}::{metadata.get('chunk_index', '')}"
                if key in seen_chunks:
                    continue
                seen_chunks.add(key)
                merged_chunks.append(chunk)
            if question_targets_edition(question):
                chunks = prefer_named_edition_chunks(question, merged_chunks, top_k)
            elif question_targets_year_competition(question):
                chunks = prefer_year_competition_chunks(question, merged_chunks, top_k)

        if seasons:
            titles = [title for season in seasons for title in season.pages]
            page_chunks = self._vector_store.get_page_chunks(wiki_id, titles)
            chunks = prefer_season_chunks(seasons, page_chunks, chunks, top_k or self._default_top_k)
            logger.info("Season scope for wiki '%s': %s", wiki_id, [season.number for season in seasons])

        if self._reranker and chunks:
            logger.info("Reranking %d candidates", len(chunks))
            chunks = self._reranker.rerank(question, chunks, top_k=self._top_k_after_rerank)

        if not chunks:
            logger.warning("No chunks retrieved for wiki '%s'", wiki_id)
            return {
                "answer": INSUFFICIENT_EVIDENCE_ANSWER,
                "sources": [],
                "evidence_quality": "empty",
                "retrieval_retried": retried,
            }

        evidence_quality = "weak" if retrieval_is_weak(question, chunks) else "ok"
        sources = [
            {
                "page_title": chunk["metadata"].get("page_title", "Unknown"),
                "page_url": chunk["metadata"].get("page_url", ""),
                "distance": chunk.get("distance", 0.0),
                "score": chunk.get("score", 0.0),
                "rrf_score": chunk.get("rrf_score"),
                "chunk_preview": chunk["text"][:200] + ("..." if len(chunk["text"]) > 200 else ""),
            }
            for chunk in chunks
        ]

        context = self._format_context(chunks)
        context_tokens = count_tokens(context)
        logger.info("Formatted context: %d tokens (%d chunks)", context_tokens, len(chunks))

        prompt = self._build_prompt(question, context, evidence_quality, season_prompt_note(seasons))
        system_prompt = self._templates.get("rag_system_prompt", _DEFAULT_SYSTEM_PROMPT)

        result = self._llm.generate_with_sources(
            prompt=prompt,
            system_prompt=system_prompt,
            max_tokens=max_tokens,
            temperature=temperature,
        )

        answer = explain_terms(result["response"], question, self._glossary)

        if self._feedback_loop:
            try:
                self._feedback_loop.record_interaction(
                    query=question,
                    wiki_id=wiki_id,
                    answer=answer,
                    sources=sources,
                )
            except Exception as exc:
                logger.warning("Feedback recording failed: %s", exc)

        return {
            "answer": answer,
            "sources": sources,
            "usage": result.get("usage"),
            "evidence_quality": evidence_quality,
            "retrieval_retried": retried,
        }

    def _format_context(self, chunks: list[dict[str, Any]]) -> str:
        """Format retrieved chunks into a context block for the LLM.

        Each chunk is prefixed with a source header that includes the
        page title, optional section name, and URL.  Chunks are
        included until the ``max_context_tokens`` budget is reached.

        Args:
            chunks: Retrieved chunk dicts.

        Returns:
            A formatted string with numbered context passages.
        """
        parts: list[str] = []
        total_tokens = 0

        for i, chunk in enumerate(chunks, 1):
            title = chunk["metadata"].get("page_title", "Unknown")
            url = chunk["metadata"].get("page_url", "")
            text = chunk["text"]

            header = f"[Source {i}] {title} ({url})"

            part = f"{header}\n{text}"
            part_tokens = count_tokens(part)

            if total_tokens + part_tokens > self._max_context_tokens:
                logger.debug(
                    "Context budget reached: %d/%d tokens after %d/%d chunks",
                    total_tokens,
                    self._max_context_tokens,
                    i - 1,
                    len(chunks),
                )
                break

            parts.append(part)
            total_tokens += part_tokens

        return "\n\n---\n\n".join(parts)

    def _build_prompt(self, question: str, context: str, evidence_quality: str = "ok", season_note: str = "") -> str:
        """Build the user prompt from the question and retrieved context.

        Args:
            question: The user's natural language question.
            context: Formatted context string.
            evidence_quality: ``ok`` or ``weak``.
            season_note: Explanation of the seasons the question is about.

        Returns:
            The complete user prompt.
        """
        evidence_note = WEAK_EVIDENCE_NOTE if evidence_quality == "weak" else PARTIAL_EVIDENCE_NOTE
        notes = [
            evidence_note,
            edition_prompt_note(question),
            season_note,
            list_note(question),
        ]
        evidence_note = " ".join(note for note in notes if note)
        template = self._templates.get("rag_user_prompt")

        if template:
            prompt = template.replace("{{question}}", question).replace("{{context}}", context)
            if "{{evidence_note}}" in prompt:
                return prompt.replace("{{evidence_note}}", evidence_note)
            return f"{prompt}\n\n{evidence_note}"

        return (
            f"Context:\n{context}\n\n"
            f"Question: {question}\n\n"
            f"{evidence_note}\n\n"
            f"Answer the question using only the context above. "
            f"State the asked fact in the first sentence. "
            f"Cite your sources by referencing the source numbers."
        )
