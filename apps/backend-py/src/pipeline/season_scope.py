"""Season-aware retrieval helpers.

Keeps a question's season in its retrieval queries, leaves out spin-off
pages, and puts the configured season pages first.
"""

from __future__ import annotations

from typing import Any

from src.pipeline.query_retrieval import SupportsRetrieve
from src.pipeline.season_catalog import Season, named_seasons

_EXCLUDED_FETCH_MULTIPLIER = 3


def season_queries(queries: list[str], seasons: list[Season]) -> list[str]:
    """Add the season to retrieval queries that lost it during expansion.

    Args:
        queries: Retrieval queries.
        seasons: Seasons the question is about.

    Returns:
        Queries that all carry a season reference.
    """
    if not seasons:
        return queries
    label = " ".join(f"season {season.number}" for season in seasons)
    return [query if named_seasons(query, 0) else f"{query} {label}" for query in queries]


def season_prompt_note(seasons: list[Season]) -> str:
    """Return a generation note that explains the requested seasons.

    Args:
        seasons: Seasons the question is about.

    Returns:
        Prompt instruction, or an empty string.
    """
    if not seasons:
        return ""
    parts = ["The question is about the main series, not a spin-off."]
    for season in seasons:
        if season.note:
            parts.append(season.note)
        if season.ends_before_winner:
            parts.append(
                f"No one has won by the end of season {season.number}. A winner named in the context won in a later "
                f"season, so never call them the winner of season {season.number}. If asked who won season "
                f"{season.number}, answer that no one did."
            )
    return " ".join(parts)


class SpinOffFilter:
    """Retriever wrapper that leaves out spin-off pages.

    Args:
        retriever: Retriever to wrap.
        excluded: Title fragments to leave out.
        default_top_k: Result count when the caller gives none.
    """

    def __init__(self, retriever: SupportsRetrieve, excluded: tuple[str, ...], default_top_k: int) -> None:
        self._retriever = retriever
        self._excluded = tuple(fragment.lower() for fragment in excluded)
        self._default_top_k = default_top_k

    def _keep(self, chunk: dict[str, Any]) -> bool:
        """Return True when a chunk is not from an excluded page."""
        title = str((chunk.get("metadata") or {}).get("page_title", "")).lower()
        return not any(fragment in title for fragment in self._excluded)

    def retrieve(self, wiki_id: str, query: str, top_k: int | None = None) -> list[dict[str, Any]]:
        """Retrieve chunks, fetching more only when some were left out.

        Args:
            wiki_id: Wiki slug.
            query: Retrieval query.
            top_k: Number of chunks to return.

        Returns:
            Ranked chunks without excluded pages.
        """
        chunks = self._retriever.retrieve(wiki_id, query, top_k=top_k)
        if all(self._keep(chunk) for chunk in chunks):
            return chunks
        limit = top_k or self._default_top_k
        wider = self._retriever.retrieve(wiki_id, query, top_k=limit * _EXCLUDED_FETCH_MULTIPLIER)
        return [chunk for chunk in wider if self._keep(chunk)][:limit]


def prefer_season_chunks(
    seasons: list[Season],
    page_chunks: list[dict[str, Any]],
    chunks: list[dict[str, Any]],
    top_k: int,
) -> list[dict[str, Any]]:
    """Put the opening chunk of each season page ahead of other results.

    Args:
        seasons: Seasons the question is about.
        page_chunks: Chunks of the configured season pages.
        chunks: Chunks from normal retrieval.
        top_k: Maximum number of chunks to keep.

    Returns:
        Deduplicated chunks, season pages first.
    """

    def key(chunk: dict[str, Any]) -> tuple[str, int]:
        metadata = chunk.get("metadata") or {}
        return str(metadata.get("page_title", "")), int(metadata.get("chunk_index", 0) or 0)

    openings = {key(chunk)[0]: chunk for chunk in page_chunks if key(chunk)[1] == 0}
    titles = dict.fromkeys(title for season in seasons for title in season.pages)
    ordered = [openings[title] for title in titles if title in openings] + chunks
    unique: dict[tuple[str, int], dict[str, Any]] = {}
    for chunk in ordered:
        unique.setdefault(key(chunk), chunk)
    return list(unique.values())[:top_k]
