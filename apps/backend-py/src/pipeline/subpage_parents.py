"""Follow wiki subpages back to their parent article titles.

History and Relationships pages often rank above the character
article.  Parent follow-up stays on the same wiki_id and only
runs when a lexical expansion phrase appears in the subpage.
"""

from __future__ import annotations

from typing import Any

_SUBPAGE_SUFFIXES = ("/History", "/Relationships")


def _chunk_text(chunk: dict[str, Any]) -> str:
    """Join chunk body and page title for phrase checks.

    Args:
        chunk: Retrieval result dict.

    Returns:
        Combined text used for lexical matching.
    """
    metadata = chunk.get("metadata") or {}
    title = str(metadata.get("page_title", ""))
    body = str(chunk.get("text", ""))
    return f"{title} {body}"


def parent_titles_from_subpages(
    chunks: list[dict[str, Any]],
    extra_terms: list[str] | None = None,
) -> list[str]:
    """Return parent titles for History or Relationships subpages.

    A subpage is followed only when its text contains one of the
    lexical expansion phrases.  That keeps generic tokens such as
    ``game`` from promoting unrelated parents.

    Args:
        chunks: Retrieval result dicts.
        extra_terms: Lexical expansion phrases used for the query.

    Returns:
        Parent page titles in retrieval order.
    """
    phrases = [term.lower() for term in extra_terms or [] if term.strip()]
    if not phrases:
        return []

    parents: list[str] = []
    for chunk in chunks:
        metadata = chunk.get("metadata") or {}
        title = str(metadata.get("page_title", "")).strip()
        if not title.endswith(_SUBPAGE_SUFFIXES):
            continue
        text = _chunk_text(chunk).lower()
        if not any(phrase in text for phrase in phrases):
            continue
        parent = title.rsplit("/", 1)[0].strip()
        if parent and parent not in parents:
            parents.append(parent)
    return parents


def prefer_parent_chunks(
    parent_chunks: list[dict[str, Any]],
    merged: list[dict[str, Any]],
    parents: list[str],
    top_k: int | None,
) -> list[dict[str, Any]]:
    """Put retrieved parent-page chunks ahead of the fused list.

    Args:
        parent_chunks: Follow-up retrieval hits for parent titles.
        merged: RRF-merged chunks.
        parents: Parent titles that should be preferred.
        top_k: Maximum number of chunks to keep.

    Returns:
        Deduplicated chunks with parent pages first.
    """
    preferred = [
        chunk for chunk in parent_chunks if str((chunk.get("metadata") or {}).get("page_title", "")) in parents
    ]
    ordered: list[dict[str, Any]] = []
    seen: set[str] = set()
    for chunk in preferred + merged:
        metadata = chunk.get("metadata") or {}
        key = f"{metadata.get('page_title', '')}::{metadata.get('chunk_index', '')}"
        if key in seen:
            continue
        seen.add(key)
        ordered.append(chunk)
    if top_k is None:
        return ordered
    return ordered[:top_k]
