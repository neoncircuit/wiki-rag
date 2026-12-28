"""Resolve underspecified questions into wiki-searchable retrieval terms.

Uses retrieved page titles from the same wiki_id and an optional
constrained rewrite.  The user does not need to type the exact title.
"""

from __future__ import annotations

from typing import Any

from src.pipeline.query_retrieval import SupportsRetrieve, retrieve_for_queries
from src.pipeline.subpage_parents import parent_titles_from_subpages, prefer_parent_chunks
from src.retrieval.evidence import content_tokens, is_underspecified
from src.retrieval.lexical_expand import lexical_retrieval_terms
from src.retrieval.query_rewriter import QueryRewriter
from src.retrieval.rrf_merger import reciprocal_rank_fusion
from src.utils.logger import get_logger

logger = get_logger(__name__)

_MAX_EVIDENCE_TITLES = 3


def _chunk_text(chunk: dict[str, Any]) -> str:
    """Join chunk body and page title for overlap checks.

    Args:
        chunk: Retrieval result dict.

    Returns:
        Combined text used for lexical overlap.
    """
    metadata = chunk.get("metadata") or {}
    title = str(metadata.get("page_title", ""))
    body = str(chunk.get("text", ""))
    return f"{title} {body}"


def evidence_page_titles(
    chunks: list[dict[str, Any]],
    limit: int = _MAX_EVIDENCE_TITLES,
    question: str = "",
    extra_terms: list[str] | None = None,
) -> list[str]:
    """Collect unique page titles from retrieved chunks.

    When ``question`` is provided, titles are kept only when the chunk
    shares content tokens with the question or extra retrieval terms.

    Args:
        chunks: Retrieval result dicts.
        limit: Maximum number of titles to keep, in retrieval order.
        question: Original user question used for overlap filtering.
        extra_terms: Additional retrieval terms such as lexical expansions.

    Returns:
        Page titles suitable for a follow-up wiki search.
    """
    support_tokens = content_tokens(question)
    for term in extra_terms or []:
        support_tokens |= content_tokens(term)

    titles: list[str] = []
    for chunk in chunks:
        metadata = chunk.get("metadata") or {}
        title = str(metadata.get("page_title", "")).strip()
        if not title or title.lower() == "unknown" or title in titles:
            continue
        if support_tokens and not (support_tokens & content_tokens(_chunk_text(chunk))):
            continue
        titles.append(title)
        if len(titles) >= limit:
            break
    return titles


def titles_matching_expansions(
    chunks: list[dict[str, Any]],
    titles: list[str],
    extra_terms: list[str],
) -> list[str]:
    """Keep titles whose chunks contain a lexical expansion phrase.

    Args:
        chunks: Retrieval result dicts.
        titles: Candidate page titles.
        extra_terms: Lexical expansion phrases.

    Returns:
        Titles that contain at least one expansion phrase.
    """
    kept: list[str] = []
    phrases = [term.lower() for term in extra_terms if term.strip()]
    for title in titles:
        for chunk in chunks:
            metadata = chunk.get("metadata") or {}
            if str(metadata.get("page_title", "")) != title:
                continue
            text = _chunk_text(chunk).lower()
            if any(phrase in text for phrase in phrases):
                kept.append(title)
                break
    return kept


def resolve_vague_retrieval(
    retriever: SupportsRetrieve,
    wiki_id: str,
    question: str,
    chunks: list[dict[str, Any]],
    top_k: int | None,
    rewriter: QueryRewriter | None,
) -> list[dict[str, Any]]:
    """Expand an underspecified question with evidence titles and a constrained rewrite.

    Specific questions are returned unchanged.  Every retrieval call stays
    scoped to ``wiki_id``.

    Args:
        retriever: Vector or hybrid retriever.
        wiki_id: Wiki slug.
        question: Original user question.
        chunks: First-pass retrieved chunks.
        top_k: Number of chunks to keep after merging.
        rewriter: Optional rewrite helper.

    Returns:
        Ranked chunk dicts.
    """
    if not is_underspecified(question) or not chunks:
        return chunks

    extra_terms = lexical_retrieval_terms(question)
    parents = parent_titles_from_subpages(chunks, extra_terms=extra_terms)
    if parents:
        parent_chunks = retrieve_for_queries(retriever, wiki_id, parents, top_k)
        if parent_chunks:
            merged_parents = reciprocal_rank_fusion([parent_chunks, chunks])
            chunks = prefer_parent_chunks(parent_chunks, merged_parents, parents, top_k)
            logger.info("Vague query parent titles for wiki '%s': %s", wiki_id, parents)

    titles = evidence_page_titles(chunks, question=question, extra_terms=extra_terms)
    if extra_terms:
        titles = titles_matching_expansions(chunks, titles, extra_terms)
    follow_up_queries: list[str] = []
    if titles:
        follow_up_queries.append(" ".join(titles))
        logger.info("Vague query expansion titles for wiki '%s': %s", wiki_id, titles)

    if rewriter is not None and titles:
        constrained = rewriter.rewrite_with_evidence(question, titles)
        if constrained and constrained not in follow_up_queries and constrained != question:
            follow_up_queries.append(constrained)

    if not follow_up_queries:
        return chunks

    extra = retrieve_for_queries(retriever, wiki_id, follow_up_queries, top_k)
    merged = reciprocal_rank_fusion([chunks, extra]) if extra else chunks
    supported_titles = set(titles)
    preserved = [
        chunk for chunk in chunks if str((chunk.get("metadata") or {}).get("page_title", "")) in supported_titles
    ]
    ordered: list[dict[str, Any]] = []
    seen: set[str] = set()
    for chunk in preserved + merged:
        metadata = chunk.get("metadata") or {}
        key = f"{metadata.get('page_title', '')}::{metadata.get('chunk_index', '')}"
        if key in seen:
            continue
        seen.add(key)
        ordered.append(chunk)
    if top_k is None:
        return ordered
    return ordered[:top_k]
