"""Year-aware retrieval helpers for Squid Game competition questions.

Years come from the user question.  These helpers do not map a calendar
year onto an edition number.
"""

from __future__ import annotations

from typing import Any

from src.pipeline.edition_scope import (
    _chunk_title,
    _has_extra_proper_name,
    _title_editions,
    named_editions,
    named_years,
)


def question_targets_year_competition(question: str) -> bool:
    """Return True when the question is about a Squid Game year, not a person.

    Args:
        question: User question.

    Returns:
        Whether year-based competition retrieval should be applied.
    """
    if named_editions(question) or not named_years(question):
        return False
    if "squid game" not in question.lower():
        return False
    return not _has_extra_proper_name(question)


def year_retrieval_queries(question: str) -> list[str]:
    """Build retrieval queries from calendar years named in the question.

    Args:
        question: User question.

    Returns:
        Extra retrieval strings for each named year.
    """
    if not question_targets_year_competition(question):
        return []
    return [f"{year} Squid Game competition" for year in named_years(question)]


def prefer_year_competition_chunks(
    question: str,
    chunks: list[dict[str, Any]],
    top_k: int | None,
) -> list[dict[str, Any]]:
    """Prefer edition pages whose text contains a year named in the question.

    Args:
        question: User question.
        chunks: Retrieved chunks for the current wiki_id.
        top_k: Maximum number of chunks to keep.

    Returns:
        Reordered chunks, truncated to ``top_k`` when provided.
    """
    years = named_years(question)
    if not question_targets_year_competition(question) or not years or not chunks:
        if top_k is None:
            return chunks
        return chunks[:top_k]

    def rank(chunk: dict[str, Any]) -> tuple[int, int]:
        title = _chunk_title(chunk)
        text = f"{title} {chunk.get('text', '')}"
        metadata = chunk.get("metadata") or {}
        chunk_index = int(metadata.get("chunk_index", 0) or 0)
        title_editions = _title_editions(title)
        if title_editions and title.lower().endswith("squid game") and any(year in text for year in years):
            return (0, chunk_index)
        return (1, chunk_index)

    ordered = sorted(enumerate(chunks), key=lambda item: (rank(item[1]), item[0]))
    result = [chunk for _, chunk in ordered]
    if top_k is None:
        return result
    return result[:top_k]
