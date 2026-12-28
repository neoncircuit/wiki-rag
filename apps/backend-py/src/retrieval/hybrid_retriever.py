"""Hybrid retriever combining vector and BM25 search.

Merges results from semantic vector retrieval and sparse BM25
keyword retrieval using Reciprocal Rank Fusion (RRF).  Provides
the same ``retrieve(wiki_id, query, top_k)`` interface as the
standard ``Retriever`` class.
"""

from typing import Any

from src.indexing.vector_store import VectorStore
from src.retrieval.bm25_index import BM25Index
from src.retrieval.retriever import Retriever
from src.retrieval.rrf_merger import reciprocal_rank_fusion
from src.utils.logger import get_logger

logger = get_logger(__name__)

_DEFAULT_FETCH_MULTIPLIER = 3
_DEFAULT_RRF_K = 60
_DEFAULT_VECTOR_WEIGHT = 1.0
_DEFAULT_BM25_WEIGHT = 1.0


class HybridRetriever:
    """Retriever that combines vector and BM25 search via RRF.

    Args:
        vector_store: The vector store for semantic retrieval.
        bm25_index: The BM25 index for keyword retrieval.
        default_top_k: Default number of final results after fusion.
        fetch_multiplier: Number of candidates to fetch from each
            retriever before RRF.  Higher values improve recall at
            the cost of latency.
        rrf_k: RRF smoothing constant.
        vector_weight: Weight for vector retrieval results.
        bm25_weight: Weight for BM25 retrieval results.
    """

    def __init__(
        self,
        vector_store: VectorStore,
        bm25_index: BM25Index,
        default_top_k: int = 5,
        fetch_multiplier: int = _DEFAULT_FETCH_MULTIPLIER,
        rrf_k: int = _DEFAULT_RRF_K,
        vector_weight: float = _DEFAULT_VECTOR_WEIGHT,
        bm25_weight: float = _DEFAULT_BM25_WEIGHT,
        max_distance: float | None = None,
    ) -> None:
        self._vector_retriever = Retriever(vector_store, max_distance=max_distance)
        self._bm25_index = bm25_index
        self._default_top_k = default_top_k
        self._fetch_multiplier = fetch_multiplier
        self._rrf_k = rrf_k
        self._vector_weight = vector_weight
        self._bm25_weight = bm25_weight

        logger.info(
            "HybridRetriever initialised (top_k=%d, fetch_x%d, rrf_k=%d, vector_w=%.1f, bm25_w=%.1f)",
            default_top_k,
            fetch_multiplier,
            rrf_k,
            vector_weight,
            bm25_weight,
        )

    def retrieve(
        self,
        wiki_id: str,
        query: str,
        top_k: int | None = None,
    ) -> list[dict[str, Any]]:
        """Search a wiki using both vector and BM25 retrieval, fused via RRF.

        Args:
            wiki_id: The wiki slug to search.
            query: Natural language query string.
            top_k: Number of final results.  Defaults to
                ``default_top_k``.

        Returns:
            A list of result dicts sorted by RRF score (descending),
            each containing ``text``, ``metadata``, ``rrf_score``,
            and either ``distance`` (from vector) or ``score``
            (from BM25).
        """
        k = top_k or self._default_top_k
        fetch_n = k * self._fetch_multiplier

        logger.info(
            "Hybrid retrieval for '%s' on '%s' (fetch=%d, final=%d)",
            query[:50],
            wiki_id,
            fetch_n,
            k,
        )

        vector_results = self._vector_retriever.retrieve(wiki_id, query, top_k=fetch_n)
        bm25_results = self._bm25_index.search(wiki_id, query, top_k=fetch_n)

        merged = reciprocal_rank_fusion(
            result_lists=[vector_results, bm25_results],
            k=self._rrf_k,
            weights=[self._vector_weight, self._bm25_weight],
        )

        return merged[:k]
