"""End-to-end RAG pipeline.

Combines retrieval with LLM generation to answer natural language
questions against a registered wiki's knowledge base.
"""

from pathlib import Path
from typing import Any

import yaml

from src.indexing.vector_store import VectorStore
from src.llm.base import BaseLLM
from src.retrieval.query_transformer import QueryTransformer
from src.retrieval.reranker import LLMReranker
from src.retrieval.retriever import Retriever
from src.utils.logger import get_logger
from src.utils.token_counter import count_tokens

logger = get_logger(__name__)

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
_PROMPT_TEMPLATES_PATH = _PROJECT_ROOT / "config" / "prompt_templates.yaml"
_MODEL_CONFIG_PATH = _PROJECT_ROOT / "config" / "model_config.yaml"

_DEFAULT_SYSTEM_PROMPT = (
    "You are a knowledgeable assistant that answers questions based "
    "only on the provided context from a wiki. "
    "Read each source passage carefully before answering. "
    "If the answer requires combining information from multiple sources, do so explicitly. "
    "If the context contains partial information, answer what you can and note what is missing. "
    "If the context does not contain enough information to answer the question, say so clearly. "
    "Be specific and detailed. Quote or paraphrase specific details from the context. "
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
        retrieval_mode: str = "vector",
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

        effective_query_expansion = enable_query_expansion or advanced_config.get("query_transformation", {}).get(
            "enabled", False
        )
        effective_hyde = enable_hyde or advanced_config.get("query_transformation", {}).get("hyde_enabled", False)
        effective_reranking = enable_reranking or advanced_config.get("reranking", {}).get("enabled", False)
        effective_top_k_after_rerank = top_k_after_rerank or advanced_config.get("reranking", {}).get(
            "top_k_after_rerank", 5
        )

        self._llm = llm
        self._max_context_tokens = effective_context_tokens
        self._templates = _load_prompt_templates()
        self._query_transformer = None
        self._reranker = None

        if effective_query_expansion or effective_hyde:
            self._query_transformer = QueryTransformer(llm)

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
        self._top_k_after_rerank = effective_top_k_after_rerank
        self._feedback_loop = feedback_loop

        logger.info(
            "RAGPipeline initialised (mode=%s, top_k=%d, max_distance=%s, max_context=%d, "
            "query_exp=%s, hyde=%s, rerank=%s)",
            effective_mode,
            effective_top_k,
            "none" if effective_max_distance is None else f"{effective_max_distance:.2f}",
            effective_context_tokens,
            effective_query_expansion,
            effective_hyde,
            effective_reranking,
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
        """
        logger.info("RAG query for wiki '%s': %s", wiki_id, question[:80])

        query_for_retrieval = question

        if self._query_transformer:
            methods = []
            if self._enable_query_expansion:
                methods.append("expand")
            if self._enable_hyde:
                methods.append("hyde")

            transform_result = self._query_transformer.transform(question, methods=methods)

            if "expanded_queries" in transform_result and self._enable_query_expansion:
                expanded = transform_result["expanded_queries"]
                logger.info("Query expansion: %d paraphrases generated", len(expanded) - 1)

                if "hypothetical_document" in transform_result and self._enable_hyde:
                    hyde_doc = transform_result["hypothetical_document"]
                    expanded.append(hyde_doc)
                    logger.info("HyDE document added to expanded queries")

                query_for_retrieval = " ".join(expanded)
            elif "hypothetical_document" in transform_result and self._enable_hyde:
                query_for_retrieval = transform_result["hypothetical_document"]
                logger.info("Using HyDE document for retrieval")
            else:
                query_for_retrieval = question

        chunks = self._retriever.retrieve(wiki_id, query_for_retrieval, top_k=top_k)

        if self._reranker and chunks:
            logger.info("Reranking %d candidates", len(chunks))
            chunks = self._reranker.rerank(question, chunks, top_k=self._top_k_after_rerank)

        if not chunks:
            logger.warning("No chunks retrieved for wiki '%s'", wiki_id)
            return {
                "answer": f"No information found for wiki '{wiki_id}'. It may not have been indexed yet.",
                "sources": [],
            }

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

        prompt = self._build_prompt(question, context)
        system_prompt = self._templates.get("rag_system_prompt", _DEFAULT_SYSTEM_PROMPT)

        result = self._llm.generate_with_sources(
            prompt=prompt,
            system_prompt=system_prompt,
            max_tokens=max_tokens,
            temperature=temperature,
        )

        if self._feedback_loop:
            try:
                self._feedback_loop.record_interaction(
                    query=question,
                    wiki_id=wiki_id,
                    answer=result["response"],
                    sources=sources,
                )
            except Exception as exc:
                logger.warning("Feedback recording failed: %s", exc)

        return {
            "answer": result["response"],
            "sources": sources,
            "usage": result.get("usage"),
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

    def _build_prompt(self, question: str, context: str) -> str:
        """Build the user prompt from the question and retrieved context.

        Args:
            question: The user's natural language question.
            context: Formatted context string.

        Returns:
            The complete user prompt.
        """
        template = self._templates.get("rag_user_prompt")

        if template:
            return template.replace("{{question}}", question).replace("{{context}}", context)

        return (
            f"Context:\n{context}\n\n"
            f"Question: {question}\n\n"
            f"Answer the question using only the context above. "
            f"Cite your sources by referencing the source numbers."
        )
