"""Query transformation for advanced retrieval.

Provides query expansion via LLM paraphrasing and hypothetical document
embeddings (HyDE) to improve retrieval quality.
"""

from typing import Any, Dict, List, Optional

from src.llm.base import BaseLLM
from src.retrieval.rrf_merger import reciprocal_rank_fusion
from src.utils.logger import get_logger

logger = get_logger(__name__)

_DEFAULT_EXPANSION_COUNT = 3


class QueryTransformer:
    """Transforms queries for improved retrieval.

    Supports multiple transformation methods:
    - ``expand``: Generate paraphrased queries via LLM
    - ``hypothetical_document``: Generate hypothetical document for query (HyDE)

    Args:
        llm: LLM provider for generating transformations.
    """

    def __init__(self, llm: BaseLLM) -> None:
        self._llm = llm
        logger.info("QueryTransformer initialised")

    def expand(self, query: str, count: int = _DEFAULT_EXPANSION_COUNT) -> List[str]:
        """Generate paraphrased queries via LLM.

        Asks the LLM to generate ``count`` different paraphrases
        of the original query, then combines with the original query
        and merges results using RRF.

        Args:
            query: Original natural language query.
            count: Number of paraphrases to generate.

        Returns:
            List of expanded queries (includes original + paraphrases).
        """
        logger.info("Expanding query: %s (count=%d)", query[:50], count)

        system_prompt = (
            "You are a query expansion assistant. "
            "Generate {count} different paraphrases of the user's query. "
            "Each paraphrase should ask the same question using different words or structure. "
            "Return only the paraphrases, one per line, with no numbering or explanation."
        )

        user_prompt = f"Paraphrase this query {count} different ways:\n{query}"

        try:
            response = self._llm.generate(
                prompt=user_prompt,
                system_prompt=system_prompt.format(count=count),
                temperature=0.5,
                max_tokens=256,
            )
        except Exception as exc:
            logger.warning("Query expansion failed: %s", exc)
            return [query]

        paraphrases = self._parse_paraphrases(response)

        if not paraphrases:
            logger.warning("No paraphrases parsed from LLM response")
            return [query]

        expanded = [query] + paraphrases

        logger.info(
            "Query expanded from 1 to %d queries",
            len(expanded),
        )

        return expanded

    def hypothetical_document(self, query: str) -> str:
        """Generate hypothetical document for the query (HyDE).

        HyDE (Hypothetical Document Embeddings) asks the LLM to
        write a hypothetical passage that would answer the query, then
        embeds that passage for retrieval. This can improve semantic
        matching for complex queries.

        Args:
            query: Original natural language query.

        Returns:
            Hypothetical document text.
        """
        logger.info("Generating hypothetical document for: %s", query[:50])

        system_prompt = (
            "You are a document generation assistant. "
            "Write a concise, factual paragraph that would answer the user's query. "
            "The passage should be written as if it were an excerpt from an encyclopedia or wiki article. "
            "Return only the passage, with no introduction or explanation."
        )

        try:
            doc = self._llm.generate(
                prompt=f"Query: {query}\n\nWrite a passage that answers this query:",
                system_prompt=system_prompt,
                temperature=0.7,
                max_tokens=512,
            )
        except Exception as exc:
            logger.warning("HyDE generation failed: %s", exc)
            return ""

        logger.info("Hypothetical document generated (length=%d)", len(doc))
        return doc

    def transform(
        self,
        query: str,
        methods: Optional[List[str]] = None,
        expansion_count: int = _DEFAULT_EXPANSION_COUNT,
    ) -> Dict[str, Any]:
        """Apply multiple transformations to a query.

        Args:
            query: Original natural language query.
            methods: List of transformation methods to apply.
                Supported: ``["expand"]``, ``["hyde"]``, or ``["expand", "hyde"]``.
                If ``None``, defaults to ``["expand"]``.
            expansion_count: Number of paraphrases for expansion method.

        Returns:
            Dict with:
            - ``original_query`` (str): The input query.
            - ``expanded_queries`` (list[str]): Paraphrased queries (if "expand" enabled).
            - ``hypothetical_document`` (str): HyDE passage (if "hyde" enabled).
        """
        if methods is None:
            methods = ["expand"]

        logger.info("Transforming query with methods: %s", methods)

        result = {"original_query": query}

        if "expand" in methods:
            result["expanded_queries"] = self.expand(query, count=expansion_count)

        if "hyde" in methods:
            result["hypothetical_document"] = self.hypothetical_document(query)

        return result

    def _parse_paraphrases(self, response: str) -> List[str]:
        """Parse paraphrased queries from LLM response.

        Handles various formats:
        - Line-separated list
        - Numbered list (1., 2., 3.)
        - Bullet list (*, -)

        Args:
            response: Raw LLM response text.

        Returns:
            List of paraphrased query strings.
        """
        lines = [line.strip() for line in response.split("\n") if line.strip()]
        paraphrases = []

        for line in lines:
            cleaned = line

            for prefix in ["1.", "2.", "3.", "4.", "5.", "*", "-"]:
                if cleaned.startswith(prefix):
                    cleaned = cleaned[len(prefix):].strip()
                    break

            if cleaned and cleaned not in paraphrases:
                paraphrases.append(cleaned)

        return paraphrases[:3]
