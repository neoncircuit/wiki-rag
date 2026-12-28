"""Per-wiki semantic retriever.

Embeds a natural language query and searches the wiki's vector
collection for the most relevant chunks.  Optionally filters out
low-relevance results by distance threshold.
"""

from typing import Any

from src.indexing.vector_store import VectorStore
from src.utils.logger import get_logger

logger = get_logger(__name__)

_DEFAULT_TOP_K = 5
_DEFAULT_MAX_DISTANCE = 1.5


class Retriever:
    """Retrieves relevant text chunks from a wiki's vector collection.

    Args:
        vector_store: The vector store instance to query.
        default_top_k: Default number of results to return.
        max_distance: Maximum distance threshold.  Results with
            distance above this value are excluded.  Set to ``None``
            to disable filtering.
    """

    def __init__(
        self,
        vector_store: VectorStore,
        default_top_k: int = _DEFAULT_TOP_K,
        max_distance: float | None = _DEFAULT_MAX_DISTANCE,
    ) -> None:
        self._vector_store = vector_store
        self._default_top_k = default_top_k
        self._max_distance = max_distance

    def retrieve(
        self,
        wiki_id: str,
        query: str,
        top_k: int | None = None,
    ) -> list[dict[str, Any]]:
        """Search a wiki's collection for chunks relevant to *query*.

        Args:
            wiki_id: The wiki slug to search.
            query: Natural language query string.
            top_k: Number of results to return.  Defaults to
                ``default_top_k``.

        Returns:
            A list of result dicts sorted by relevance (ascending
            distance), each containing ``text``, ``metadata`` (with
            ``page_title`` and ``page_url``), and ``distance``.
            Results exceeding the distance threshold are excluded.
        """
        k = top_k or self._default_top_k
        logger.info("Retrieving top-%d results for '%s' from wiki '%s'", k, query[:50], wiki_id)

        results = self._vector_store.query(
            wiki_id=wiki_id,
            query_text=query,
            top_k=k,
        )

        if self._max_distance is not None:
            before = len(results)
            results = [r for r in results if r["distance"] <= self._max_distance]
            if len(results) < before:
                logger.debug(
                    "Filtered %d/%d results exceeding distance threshold %.2f",
                    before - len(results),
                    before,
                    self._max_distance,
                )

        logger.info("Retrieved %d results for wiki '%s'", len(results), wiki_id)
        return results
