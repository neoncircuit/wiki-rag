"""Reciprocal Rank Fusion (RRF) for merging ranked result lists.

Combines results from multiple retrieval systems (e.g. vector
search and BM25) into a single ranked list using the RRF formula:

    RRF(d) = 1 / (k + rank(d))

where ``k`` is a smoothing constant (default 60) and ``rank(d)`` is
the position of document ``d`` in each individual ranking.  Results
are deduplicated by a synthetic key derived from chunk metadata.
"""

from typing import Any, Dict, List, Optional

from src.utils.logger import get_logger

logger = get_logger(__name__)

_DEFAULT_K = 60


def _make_doc_id(result: Dict[str, Any]) -> str:
    """Build a deduplication key from a result dict.

    Uses ``page_title`` and ``chunk_index`` from metadata to
    identify unique chunks across different retrieval systems.

    Args:
        result: A retrieval result dict with ``metadata``.

    Returns:
        A string key like ``"Page Title::3"``.
    """
    meta = result.get("metadata", {})
    page_title = meta.get("page_title", "")
    chunk_index = meta.get("chunk_index", "")
    return f"{page_title}::{chunk_index}"


def reciprocal_rank_fusion(
    result_lists: List[List[Dict[str, Any]]],
    k: int = _DEFAULT_K,
    weights: Optional[List[float]] = None,
) -> List[Dict[str, Any]]:
    """Merge multiple ranked result lists using Reciprocal Rank Fusion.

    Each inner list should contain result dicts with ``text``,
    ``metadata``, and either ``distance`` (vector) or ``score``
    (BM25).  Results are assumed to be pre-sorted by relevance
    within each list (best first).

    Args:
        result_lists: A list of ranked result lists, one per
            retrieval system.
        k: RRF smoothing constant.  Higher values flatten the
            differences between ranks.
        weights: Optional per-list weights.  Defaults to equal
            weighting (``1.0`` for each list).

    Returns:
        A list of merged result dicts sorted by RRF score
        (descending).  Each result includes an additional
        ``rrf_score`` field.  Duplicates (same doc id) are
        merged by summing their RRF scores.
    """
    if not result_lists:
        return []

    if weights is None:
        weights = [1.0] * len(result_lists)
    elif len(weights) != len(result_lists):
        logger.warning(
            "Weight count (%d) != result list count (%d), using equal weights",
            len(weights), len(result_lists),
        )
        weights = [1.0] * len(result_lists)

    rrf_scores: Dict[str, float] = {}
    doc_data: Dict[str, Dict[str, Any]] = {}

    for list_idx, results in enumerate(result_lists):
        weight = weights[list_idx]
        for rank, result in enumerate(results, 1):
            doc_id = _make_doc_id(result)

            score = weight / (k + rank)
            rrf_scores[doc_id] = rrf_scores.get(doc_id, 0.0) + score

            if doc_id not in doc_data:
                doc_data[doc_id] = dict(result)

    merged = []
    for doc_id, rrf_score in sorted(rrf_scores.items(), key=lambda x: x[1], reverse=True):
        entry = dict(doc_data[doc_id])
        entry["rrf_score"] = rrf_score
        merged.append(entry)

    logger.info(
        "RRF merged %d lists into %d unique results",
        len(result_lists), len(merged),
    )
    return merged
