"""Retrieval orchestration for rewrite, expansion, and weak-evidence retry.

Keeps ``RAGPipeline.query`` focused on generation while this module
prepares retrieval queries, merges candidate lists, and retries once
when the first pass looks weak.
"""

from __future__ import annotations

from typing import Any, Protocol

from src.retrieval.evidence import is_underspecified, retrieval_is_weak
from src.retrieval.lexical_expand import lexical_retrieval_terms
from src.retrieval.query_rewriter import QueryRewriter
from src.retrieval.query_transformer import QueryTransformer
from src.retrieval.rrf_merger import reciprocal_rank_fusion
from src.utils.logger import get_logger

logger = get_logger(__name__)


class SupportsRetrieve(Protocol):
    """Retriever interface used by the query pipeline."""

    def retrieve(self, wiki_id: str, query: str, top_k: int | None = None) -> list[dict[str, Any]]:
        """Return ranked chunks for *wiki_id* and *query*."""


def retrieve_for_queries(
    retriever: SupportsRetrieve,
    wiki_id: str,
    queries: list[str],
    top_k: int | None,
) -> list[dict[str, Any]]:
    """Retrieve for one or more queries and merge with RRF.

    Args:
        retriever: Vector or hybrid retriever.
        wiki_id: Wiki slug.  Isolation is enforced by the retriever.
        queries: Retrieval queries, original first.
        top_k: Number of chunks to keep after merging.

    Returns:
        Ranked chunk dicts.
    """
    unique_queries: list[str] = []
    for query in queries:
        cleaned = query.strip()
        if cleaned and cleaned not in unique_queries:
            unique_queries.append(cleaned)

    if not unique_queries:
        return []

    result_lists = [retriever.retrieve(wiki_id, query, top_k=top_k) for query in unique_queries]
    if len(result_lists) == 1:
        return result_lists[0]

    merged = reciprocal_rank_fusion(result_lists)
    if top_k is None:
        return merged
    return merged[:top_k]


def build_retrieval_queries(
    question: str,
    rewriter: QueryRewriter | None,
    transformer: QueryTransformer | None,
    enable_expansion: bool,
    enable_hyde: bool,
    expansion_count: int,
    rewrite_underspecified: bool,
) -> tuple[list[str], bool]:
    """Build the retrieval query list for a user question.

    Args:
        question: Original user question.
        rewriter: Optional rewrite helper.
        transformer: Optional expansion / HyDE helper.
        enable_expansion: Whether to add LLM paraphrases.
        enable_hyde: Whether to add a HyDE passage.
        expansion_count: Number of paraphrases to request.
        rewrite_underspecified: Whether to rewrite vague questions.

    Returns:
        Tuple of retrieval queries and whether a rewrite was applied.
    """
    queries = [question]
    rewritten = False

    if rewrite_underspecified and is_underspecified(question):
        lexical_terms = lexical_retrieval_terms(question)
        if lexical_terms:
            logger.info("Lexical expansion used as primary retrieval query")
            return lexical_terms, True
        if rewriter is not None:
            rewrite = rewriter.rewrite(question)
            if rewrite and rewrite not in queries:
                queries.append(rewrite)
                rewritten = True
                logger.info("Underspecified query rewrite added for retrieval")

    if transformer is not None and (enable_expansion or enable_hyde):
        methods: list[str] = []
        if enable_expansion:
            methods.append("expand")
        if enable_hyde:
            methods.append("hyde")
        transform_result = transformer.transform(question, methods=methods, expansion_count=expansion_count)
        if enable_expansion:
            for item in transform_result.get("expanded_queries", []):
                if item and item not in queries:
                    queries.append(item)
        hyde_doc = transform_result.get("hypothetical_document")
        if enable_hyde and hyde_doc and hyde_doc not in queries:
            queries.append(hyde_doc)

    return queries, rewritten


def retrieve_with_retry(
    retriever: SupportsRetrieve,
    wiki_id: str,
    question: str,
    queries: list[str],
    top_k: int | None,
    rewriter: QueryRewriter | None,
    already_rewritten: bool,
    retry_on_weak: bool,
) -> tuple[list[dict[str, Any]], bool]:
    """Retrieve chunks and retry once if the first pass looks weak.

    Args:
        retriever: Vector or hybrid retriever.
        wiki_id: Wiki slug.
        question: Original user question, used to judge evidence.
        queries: Initial retrieval queries.
        top_k: Number of chunks to return.
        rewriter: Optional rewrite helper for the retry query.
        already_rewritten: Whether the first pass already used a rewrite.
        retry_on_weak: Whether a weak first pass should retry.

    Returns:
        Tuple of retrieved chunks and whether the retry ran.
    """
    chunks = retrieve_for_queries(retriever, wiki_id, queries, top_k)
    if not retry_on_weak or not retrieval_is_weak(question, chunks):
        return chunks, False

    retry_queries: list[str] = []
    if rewriter is not None and not already_rewritten and is_underspecified(question):
        rewrite = rewriter.rewrite(question)
        if rewrite and rewrite != question and rewrite not in queries:
            retry_queries.append(rewrite)
    elif already_rewritten and question not in queries:
        retry_queries.append(question)

    if not retry_queries:
        return chunks, False

    logger.info("Weak retrieval for wiki '%s'; retrying once with rewritten query", wiki_id)
    retry_chunks = retrieve_for_queries(retriever, wiki_id, retry_queries, top_k)
    merged = reciprocal_rank_fusion([chunks, retry_chunks]) if chunks else retry_chunks
    if top_k is not None:
        merged = merged[:top_k]
    return merged, True
