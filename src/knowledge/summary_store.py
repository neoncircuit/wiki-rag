"""Storage for page-level summaries.

Stores summaries in a dedicated ChromaDB collection for
two-stage retrieval: page summaries first, then detailed chunks.
"""

from typing import Any

from src.indexing.vector_store import VectorStore
from src.utils.logger import get_logger

logger = get_logger(__name__)


class SummaryStore:
    """Stores and retrieves page-level summaries.

    Uses ChromaDB with a separate collection for each wiki:
    `{wiki_id}_summaries`. This enables two-stage retrieval:
    1. Search page summaries for broad topic matching
    2. Retrieve detailed chunks from top-matching pages

    Args:
        vector_store: The vector store instance for storage.
    """

    def __init__(self, vector_store: VectorStore) -> None:
        self._vector_store = vector_store
        logger.info("SummaryStore initialised")

    def _get_collection_name(self, wiki_id: str) -> str:
        """Get the ChromaDB collection name for summaries.

        Args:
            wiki_id: The wiki slug.

        Returns:
            The collection name in format `{wiki_id}_summaries`.
        """
        return f"{wiki_id}_summaries"

    def upsert_summaries(
        self,
        wiki_id: str,
        summaries: list[dict[str, str]],
    ) -> int:
        """Store or update page summaries in the wiki's summary collection.

        Args:
            wiki_id: The wiki slug.
            summaries: List of summary dicts, each containing:
                - ``title`` (str): The page title.
                - ``summary`` (str): The generated summary text.
                - ``metadata`` (dict, optional): Additional metadata.

        Returns:
            Number of summaries upserted.
        """
        if not summaries:
            logger.warning("No summaries to upsert for wiki '%s'", wiki_id)
            return 0

        collection_name = self._get_collection_name(wiki_id)

        chunks = []
        for summary in summaries:
            title = summary.get("title", "")
            summary_text = summary.get("summary", "")
            metadata = summary.get("metadata", {})

            if not title or not summary_text:
                logger.warning("Skipping summary with missing title or text")
                continue

            chunks.append(
                {
                    "text": summary_text,
                    "metadata": {
                        "wiki_id": wiki_id,
                        "page_title": title,
                        "page_type": "summary",
                        **metadata,
                    },
                }
            )

        if not chunks:
            logger.warning("No valid summaries to upsert")
            return 0

        count = self._vector_store.upsert_chunks(wiki_id, chunks, collection_name=collection_name)

        logger.info("Upserted %d summaries into collection '%s'", count, collection_name)

        return count

    def search_summaries(
        self,
        wiki_id: str,
        query: str,
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        """Search page summaries for a query.

        Args:
            wiki_id: The wiki slug.
            query: Natural language query.
            top_k: Number of results to return.

        Returns:
            List of summary result dicts with ``text``, ``metadata``, and ``distance``.
        """
        collection_name = self._get_collection_name(wiki_id)

        results = self._vector_store.query(
            wiki_id=wiki_id,
            query_text=query,
            top_k=top_k,
            collection_name=collection_name,
        )

        logger.info(
            "Searched summaries for '%s': %d results",
            query[:50],
            len(results),
        )

        return results

    def delete_collection(self, wiki_id: str) -> bool:
        """Delete the summary collection for a wiki.

        Args:
            wiki_id: The wiki slug.

        Returns:
            True if collection existed and was deleted, False otherwise.
        """
        collection_name = self._get_collection_name(wiki_id)

        result = self._vector_store.delete_collection(wiki_id, collection_name=collection_name)

        if result:
            logger.info("Deleted summary collection '%s'", collection_name)

        return result
