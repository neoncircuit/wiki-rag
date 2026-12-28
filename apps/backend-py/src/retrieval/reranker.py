"""LLM-based reranking of retrieval results.

Uses an LLM to score retrieved candidates by their relevance
to the query, enabling more accurate final ranking.
"""

from typing import Any

from src.llm.base import BaseLLM
from src.utils.logger import get_logger

logger = get_logger(__name__)

_DEFAULT_TOP_K = 5


class LLMReranker:
    """Reranks retrieved chunks using LLM relevance scoring.

    Takes a list of candidate chunks and asks the LLM to score
    each chunk's relevance to the query on a scale (e.g., 0-10).
    Chunks are then re-sorted by score and top-k are returned.

    This approach is effective for:
    - Complex queries where semantic similarity alone is insufficient
    - Multi-faceted questions requiring synthesis
    - Improving precision over raw vector search

    Args:
        llm: LLM provider for relevance scoring.
    """

    def __init__(self, llm: BaseLLM) -> None:
        self._llm = llm
        logger.info("LLMReranker initialised")

    def rerank(
        self,
        query: str,
        candidates: list[dict[str, Any]],
        top_k: int = _DEFAULT_TOP_K,
    ) -> list[dict[str, Any]]:
        """Rerank candidates by LLM relevance scoring.

        Args:
            query: The original query.
            candidates: List of candidate chunk dicts, each containing
                ``text`` and ``metadata``.
            top_k: Number of top results to return after reranking.

        Returns:
            Reranked list of chunk dicts, each with an additional
            ``rerank_score`` field, sorted by score descending.
        """
        if not candidates:
            logger.warning("No candidates to rerank")
            return []

        logger.info("Reranking %d candidates for query: %s", len(candidates), query[:50])

        system_prompt = (
            "You are a relevance scoring assistant. "
            "You will be given a query and several text passages. "
            "Score each passage's relevance to the query on a scale of 0 to 10, "
            "where 0 means completely irrelevant and 10 means highly relevant and directly answers the query. "
            "Consider factual accuracy, completeness, and directness. "
            "OUTPUT ONLY a JSON array of numbers. No other text."
        )

        candidates_text = "\n\n".join(
            f"[Passage {i + 1}]\n{candidate['text']}" for i, candidate in enumerate(candidates)
        )

        user_prompt = (
            f"Query: {query}\n\n"
            f"Score the relevance of these {len(candidates)} passages:\n\n{candidates_text}\n\n"
            f"Output ONLY a JSON array of {len(candidates)} scores like [7, 5, 8, 9, 6]. No other text."
        )

        try:
            response = self._llm.generate(
                prompt=user_prompt,
                system_prompt=system_prompt,
                temperature=0.2,
                max_tokens=256,
            )
        except Exception as exc:
            logger.warning("Reranking failed: %s", exc)
            return candidates[:top_k]

        scores = self._parse_scores(response)

        if len(scores) != len(candidates):
            logger.warning(
                "Score count mismatch: expected %d, got %d",
                len(candidates),
                len(scores),
            )
            return candidates[:top_k]

        for i, candidate in enumerate(candidates):
            candidate["rerank_score"] = float(scores[i])

        reranked = sorted(candidates, key=lambda x: x["rerank_score"], reverse=True)

        logger.info("Reranking complete: top scores = %s", [c["rerank_score"] for c in reranked[:3]])

        return reranked[:top_k]

    def _parse_scores(self, response: str) -> list[float]:
        """Parse JSON array of scores from LLM response.

        Handles various formats:
        - JSON array: [7, 5, 8, 9, 6]
        - Embedded JSON: "Here are the scores: [7, 5, 8, 9, 6]"
        - Text with numbers: "7, 5, 8, 9, 6"

        Args:
            response: Raw LLM response text.

        Returns:
            List of float scores.
        """
        import json
        import re

        response = response.strip()

        # Try direct JSON parse.
        try:
            scores = json.loads(response)
            if isinstance(scores, list):
                return [float(s) for s in scores]
        except json.JSONDecodeError:
            pass

        # Try to find a JSON array embedded in the response.
        bracket_match = re.search(r"\[[\d\s,.\-]+\]", response)
        if bracket_match:
            try:
                scores = json.loads(bracket_match.group())
                if isinstance(scores, list):
                    return [float(s) for s in scores]
            except (json.JSONDecodeError, ValueError):
                pass

        # Fallback: extract all numbers, keep only those in valid score range (0-10).
        numbers = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", response)]
        valid_scores = [n for n in numbers if 0 <= n <= 10]
        if valid_scores:
            return valid_scores

        return numbers
