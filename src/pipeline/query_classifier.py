"""Query complexity classifier for adaptive RAG routing.

Classifies natural language queries by complexity to enable the
adaptive pipeline to route simple queries to LLM-only and complex
multi-hop queries to the retrieval agent.
"""

import json
import re
from enum import Enum
from typing import Optional

from src.utils.logger import get_logger

logger = get_logger(__name__)

_CLASSIFICATION_PROMPT = (
    "Classify the following query by complexity.\n\n"
    "Rules:\n"
    "- SIMPLE: Direct factual lookup, single entity, short answer expected. "
    "Examples: \"Who is X?\", \"What is Y?\", \"When did Z happen?\"\n"
    "- MEDIUM: Requires retrieval and some synthesis. "
    "Examples: \"Compare X and Y\", \"What are the main features of X?\", "
    "\"How does X work?\"\n"
    "- COMPLEX: Multi-hop reasoning, aggregation across sources, or "
    "requires multiple retrieval steps. "
    "Examples: \"How does X relate to Y and affect Z?\", "
    "\"List all characters who appeared in both season 1 and season 3\", "
    "\"What are the differences between the game mechanics in early vs late updates?\"\n\n"
    "Query: {query}\n\n"
    "Respond with ONLY one of these exact words: SIMPLE, MEDIUM, COMPLEX"
)


class QueryComplexity(Enum):
    """Complexity level for a natural language query."""

    SIMPLE = "SIMPLE"
    MEDIUM = "MEDIUM"
    COMPLEX = "COMPLEX"


class QueryClassifier:
    """Classifies queries by complexity using an LLM.

    Uses a single LLM call to determine whether a query is best
    handled by direct LLM generation, standard RAG retrieval, or
    a multi-step retrieval agent.

    Args:
        llm: An LLM provider instance.
    """

    def __init__(self, llm) -> None:
        self._llm = llm

    def classify(self, query: str) -> QueryComplexity:
        """Classify a query by its complexity.

        Args:
            query: The user's natural language question.

        Returns:
            A ``QueryComplexity`` enum value.  Falls back to
            ``MEDIUM`` on any parsing or LLM failure.
        """
        try:
            prompt = _CLASSIFICATION_PROMPT.format(query=query)
            response = self._llm.generate(
                prompt=prompt,
                system_prompt="You are a query classifier. Respond with only one word: SIMPLE, MEDIUM, or COMPLEX.",
                max_tokens=16,
                temperature=0.0,
            )

            complexity = self._parse_response(response.strip())
            logger.info("Query classified as %s: %s", complexity.value, query[:60])
            return complexity
        except Exception as exc:
            logger.warning("Query classification failed, defaulting to MEDIUM: %s", exc)
            return QueryComplexity.MEDIUM

    @staticmethod
    def _parse_response(response: str) -> QueryComplexity:
        """Parse the LLM response into a QueryComplexity enum.

        Matches against the enum values case-insensitively, handling
        extra whitespace, quotes, or surrounding text.

        Args:
            response: Raw LLM response text.

        Returns:
            The matched ``QueryComplexity``, or ``MEDIUM`` as fallback.
        """
        upper = response.upper().strip()

        for complexity in QueryComplexity:
            if complexity.value in upper:
                return complexity

        match = re.search(r"(SIMPLE|MEDIUM|COMPLEX)", upper)
        if match:
            return QueryComplexity(match.group(1))

        logger.debug("Could not parse classification from response: %s", response)
        return QueryComplexity.MEDIUM
