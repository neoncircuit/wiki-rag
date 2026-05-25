"""Adaptive RAG pipeline that routes queries by complexity.

Uses a query classifier to determine the best retrieval strategy:
SIMPLE queries go directly to the LLM, MEDIUM queries use standard
RAG, and COMPLEX queries are handled by the multi-step retrieval agent.
"""

from typing import Any

from src.indexing.vector_store import VectorStore
from src.llm.base import BaseLLM
from src.pipeline.agent import RetrievalAgent
from src.pipeline.query_classifier import QueryClassifier, QueryComplexity
from src.pipeline.rag_pipeline import RAGPipeline
from src.utils.logger import get_logger

logger = get_logger(__name__)


class AdaptiveRAGPipeline:
    """Query-routing pipeline that selects the optimal strategy.

    Wraps ``RAGPipeline`` and ``RetrievalAgent`` via composition.
    Classifies each incoming query and routes it to the appropriate
    handler based on its complexity.

    Args:
        llm: An LLM provider instance.
        vector_store: The vector store for retrieval.
        rag_pipeline: A pre-configured ``RAGPipeline`` instance.
        agent: An optional ``RetrievalAgent`` instance for complex queries.
            If ``None``, complex queries fall back to the RAG pipeline.
        max_agent_iterations: Maximum iterations for the retrieval agent.
            Only used when ``agent`` is ``None`` and an agent must be
            created on demand.
        default_top_k: Default number of chunks to retrieve.
    """

    def __init__(
        self,
        llm: BaseLLM,
        vector_store: VectorStore,
        rag_pipeline: RAGPipeline,
        agent: RetrievalAgent | None = None,
        max_agent_iterations: int = 5,
        default_top_k: int = 5,
    ) -> None:
        self._llm = llm
        self._vector_store = vector_store
        self._rag_pipeline = rag_pipeline
        self._agent = agent
        self._max_agent_iterations = max_agent_iterations
        self._default_top_k = default_top_k

        self._classifier = QueryClassifier(llm)

        logger.info(
            "AdaptiveRAGPipeline initialised (agent=%s, max_iterations=%d)",
            "provided" if agent else "lazy",
            max_agent_iterations,
        )

    def query(
        self,
        wiki_id: str,
        question: str,
        top_k: int | None = None,
        max_tokens: int = 1024,
        temperature: float = 0.3,
    ) -> dict[str, Any]:
        """Route a query to the optimal retrieval strategy.

        Classifies the query, selects the appropriate handler, and
        returns a result in the standard format plus a
        ``routing_decision`` field.

        Args:
            wiki_id: The wiki slug to query.
            question: Natural language question.
            top_k: Number of chunks to retrieve for RAG mode.
            max_tokens: Max response tokens from the LLM.
            temperature: LLM sampling temperature.

        Returns:
            A dict with:
            - ``answer`` (str): The LLM-generated answer.
            - ``sources`` (list[dict]): Source metadata.
            - ``usage`` (dict, optional): Token usage.
            - ``routing_decision`` (str): The complexity classification
              and strategy used (e.g. ``"MEDIUM -> rag"``).
        """
        k = top_k or self._default_top_k
        complexity = self._classifier.classify(question)
        strategy = self._select_strategy(complexity)

        logger.info(
            "Adaptive routing: %s -> %s for '%s'",
            complexity.value,
            strategy,
            question[:60],
        )

        if strategy == "llm_only":
            result = self._handle_simple(question, max_tokens, temperature)
        elif strategy == "rag":
            result = self._rag_pipeline.query(
                wiki_id,
                question,
                top_k=k,
                max_tokens=max_tokens,
                temperature=temperature,
            )
        elif strategy == "agent":
            result = self._handle_agent(
                wiki_id,
                question,
                k,
                max_tokens,
                temperature,
            )
        else:
            result = self._rag_pipeline.query(
                wiki_id,
                question,
                top_k=k,
                max_tokens=max_tokens,
                temperature=temperature,
            )

        result["routing_decision"] = f"{complexity.value} -> {strategy}"
        return result

    def _select_strategy(self, complexity: QueryComplexity) -> str:
        """Map a complexity level to a strategy name.

        Args:
            complexity: The classified query complexity.

        Returns:
            A strategy string: ``"llm_only"``, ``"rag"``, or ``"agent"``.
        """
        if complexity == QueryComplexity.SIMPLE:
            return "llm_only"
        elif complexity == QueryComplexity.COMPLEX:
            return "agent" if self._agent is not None else "rag"
        else:
            return "rag"

    def _get_or_create_agent(self) -> RetrievalAgent:
        """Get the existing agent or create one on demand.

        Returns:
            A ``RetrievalAgent`` instance.

        Raises:
            RuntimeError: If the agent cannot be created.
        """
        if self._agent:
            return self._agent

        from src.retrieval.retriever import Retriever

        retriever = Retriever(self._vector_store, default_top_k=self._default_top_k)
        self._agent = RetrievalAgent(
            llm=self._llm,
            retriever=retriever,
            max_iterations=self._max_agent_iterations,
        )
        return self._agent

    def _handle_simple(
        self,
        question: str,
        max_tokens: int,
        temperature: float,
    ) -> dict[str, Any]:
        """Handle a SIMPLE query with LLM-only generation.

        Args:
            question: The user's question.
            max_tokens: Max response tokens.
            temperature: LLM temperature.

        Returns:
            A result dict with ``answer``, ``sources``, and ``usage``.
        """
        system_prompt = (
            "You are a helpful assistant. Answer the question directly and concisely. If you are unsure, say so."
        )

        try:
            result = self._llm.generate_with_sources(
                prompt=question,
                system_prompt=system_prompt,
                max_tokens=max_tokens,
                temperature=temperature,
            )
            return {
                "answer": result["response"],
                "sources": [],
                "usage": result.get("usage"),
            }
        except Exception as exc:
            logger.warning("LLM-only generation failed: %s", exc)
            return {
                "answer": f"Error generating answer: {exc}",
                "sources": [],
            }

    def _handle_agent(
        self,
        wiki_id: str,
        question: str,
        top_k: int,
        max_tokens: int,
        temperature: float,
    ) -> dict[str, Any]:
        """Handle a COMPLEX query with the retrieval agent.

        Falls back to RAG if the agent is not available.

        Args:
            wiki_id: The wiki slug.
            question: The user's question.
            top_k: Number of results per retrieval.
            max_tokens: Max response tokens.
            temperature: LLM temperature.

        Returns:
            A result dict from the agent or RAG fallback.
        """
        try:
            agent = self._get_or_create_agent()
            return agent.run(wiki_id, question, top_k=top_k)
        except Exception as exc:
            logger.warning("Agent execution failed, falling back to RAG: %s", exc)
            return self._rag_pipeline.query(
                wiki_id,
                question,
                top_k=top_k,
                max_tokens=max_tokens,
                temperature=temperature,
            )
