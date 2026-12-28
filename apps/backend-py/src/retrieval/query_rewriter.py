"""Conservative retrieval rewrite for underspecified wiki questions.

The rewriter produces a search query.  It does not answer the user
question and it does not invent page titles as facts.
"""

from __future__ import annotations

import re

from src.llm.base import BaseLLM
from src.utils.logger import get_logger

logger = get_logger(__name__)

_REWRITE_SYSTEM_PROMPT = (
    "You rewrite wiki search queries. "
    "Return one concise search query and nothing else. "
    "Keep names and titles that already appear in the question. "
    "Add likely synonyms and related wiki terms that would help keyword "
    "and semantic retrieval. "
    "Do not answer the question. Do not invent plot details. "
    "Do not use quotation marks, JSON, lists, or placeholders such as "
    "[Title of Work]."
)

_PLACEHOLDER_RE = re.compile(r"\[[^\]]+\]")
_JSONISH_RE = re.compile(r"[\{\}\[\]]")
_MAX_REWRITE_CHARS = 180


def is_usable_rewrite(rewritten: str) -> bool:
    """Return True when rewrite text is safe to use for retrieval.

    Args:
        rewritten: Candidate rewrite after cleaning.

    Returns:
        Whether the rewrite is a plain search string.
    """
    text = rewritten.strip()
    if not text:
        return False
    if len(text) > _MAX_REWRITE_CHARS:
        return False
    if any(mark in text for mark in "\"'`"):
        return False
    if _PLACEHOLDER_RE.search(text) or _JSONISH_RE.search(text):
        return False
    lowered = text.lower()
    return "title of work" not in lowered


class QueryRewriter:
    """Rewrites a user question into a retrieval query.

    Args:
        llm: LLM provider used to produce the rewrite.
    """

    def __init__(self, llm: BaseLLM) -> None:
        self._llm = llm
        logger.info("QueryRewriter initialised")

    def rewrite(self, query: str) -> str:
        """Rewrite *query* for retrieval, falling back to the original.

        Args:
            query: Original user question.

        Returns:
            A rewritten search query, or the original query if the
            rewrite fails or is unusable.
        """
        original = query.strip()
        if not original:
            return query

        try:
            response = self._llm.generate(
                prompt=f"Rewrite this wiki question as a search query:\n{original}",
                system_prompt=_REWRITE_SYSTEM_PROMPT,
                temperature=0.0,
                max_tokens=80,
            )
        except Exception as exc:
            logger.warning("Query rewrite failed: %s", exc)
            return original

        rewritten = self._clean_response(response)
        if not is_usable_rewrite(rewritten):
            logger.warning("Query rewrite returned unusable text; keeping original question")
            return original

        logger.info("Rewrote retrieval query '%s' -> '%s'", original[:60], rewritten[:60])
        return rewritten

    def rewrite_with_evidence(self, query: str, titles: list[str]) -> str:
        """Rewrite *query* using retrieved wiki titles as allowed search terms.

        Args:
            query: Original user question.
            titles: Page titles retrieved from the same wiki.

        Returns:
            A constrained rewrite, or the original query if the rewrite
            is unusable.
        """
        original = query.strip()
        cleaned_titles = [title.strip() for title in titles if title.strip()]
        if not original or not cleaned_titles:
            return original or query

        title_list = "; ".join(cleaned_titles)
        prompt = (
            "Rewrite this wiki question as a search query using only terms "
            "from the question and these retrieved page titles:\n"
            f"Question: {original}\n"
            f"Titles: {title_list}"
        )
        try:
            response = self._llm.generate(
                prompt=prompt,
                system_prompt=_REWRITE_SYSTEM_PROMPT,
                temperature=0.0,
                max_tokens=80,
            )
        except Exception as exc:
            logger.warning("Constrained query rewrite failed: %s", exc)
            return original

        rewritten = self._clean_response(response)
        if not is_usable_rewrite(rewritten):
            logger.warning("Constrained rewrite returned unusable text; keeping original question")
            return original
        logger.info("Constrained rewrite '%s' -> '%s'", original[:60], rewritten[:60])
        return rewritten

    @staticmethod
    def _clean_response(response: str) -> str:
        """Normalise a rewrite response to a single query line.

        Args:
            response: Raw LLM text.

        Returns:
            Cleaned rewrite text, or an empty string.
        """
        if not response:
            return ""

        lines = [line.strip() for line in response.splitlines() if line.strip()]
        if not lines:
            return ""

        candidate = lines[0]
        prefixes = ("search query:", "query:", "rewrite:")
        lowered = candidate.lower()
        for prefix in prefixes:
            if lowered.startswith(prefix):
                candidate = candidate[len(prefix) :].strip()
                break
        if len(candidate) >= 2 and candidate[0] == candidate[-1] and candidate[0] in "\"'":
            candidate = candidate[1:-1].strip()
        return candidate.strip()
