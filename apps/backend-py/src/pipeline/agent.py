"""Retrieval agent for multi-hop question answering.

Uses a ReAct-style loop where the LLM selects tools (search, lookup,
summarize, finish) to iteratively gather information and compose a
final answer.  Falls back to vector-only retrieval on parse failure.
"""

import re
from typing import Any

from src.llm.base import BaseLLM
from src.utils.logger import get_logger

logger = get_logger(__name__)

_MAX_PARSE_RETRIES = 3

_SYSTEM_PROMPT = (
    "You are a research assistant answering questions about a wiki. "
    "You have access to the following tools:\n\n"
    "1. search(query: str) - Search the wiki for pages matching a query. "
    "Returns page titles and brief content snippets.\n"
    "2. lookup(page_title: str) - Get detailed information about a specific page. "
    "Returns the full page content.\n"
    "3. summarize(topic: str, context: str) - Summarize information about a topic "
    "given the provided context. Returns a concise summary.\n"
    "4. finish(answer: str) - Provide your final answer to the user's question.\n\n"
    "To use a tool, output EXACTLY one line in this format:\n"
    '  TOOL_NAME(arg1="value1", arg2="value2")\n\n'
    "Rules:\n"
    "- Output ONLY the tool call line, nothing else.\n"
    "- Use search to find relevant pages, then lookup to get details.\n"
    "- Use summarize to combine information from multiple sources.\n"
    "- Call finish when you have enough information to answer the question.\n"
    "- For simple questions, you may call search then finish immediately.\n"
    "- For complex questions requiring multiple sources, use multiple tool calls.\n"
    "- Always call finish with your final answer."
)

_TOOL_PATTERN = re.compile(
    r"^(\w+)\((.*)\)$",
    re.DOTALL,
)

_ARG_PATTERN = re.compile(
    r'(\w+)\s*=\s*["\']([^"\']*)["\']',
)


class RetrievalAgent:
    """Multi-step retrieval agent for complex queries.

    Iteratively selects and executes tools (search, lookup, summarize,
    finish) to gather information from a wiki's knowledge base and
    compose a comprehensive answer.

    The agent uses plain-text tool calls in the LLM response, parsed
    via regex.  This approach works with both Ollama and Claude without
    requiring structured output support.

    Args:
        llm: An LLM provider instance.
        retriever: A retriever instance with a ``retrieve(wiki_id, query, top_k)``
            method (e.g. ``Retriever`` or ``HybridRetriever``).
        knowledge_graph: An optional ``KnowledgeGraph`` instance for
            page lookup and related page discovery.
        max_iterations: Maximum number of tool-call iterations before
            forcing a finish.  Defaults to 5.
    """

    def __init__(
        self,
        llm: BaseLLM,
        retriever: Any,
        knowledge_graph: Any | None = None,
        max_iterations: int = 5,
    ) -> None:
        self._llm = llm
        self._retriever = retriever
        self._knowledge_graph = knowledge_graph
        self._max_iterations = max_iterations

        self._wiki_id: str = ""
        self._question: str = ""
        self._collected_context: list[str] = []
        self._tool_trace: list[dict[str, Any]] = []

        logger.info(
            "RetrievalAgent initialised (max_iterations=%d, kg=%s)",
            max_iterations,
            knowledge_graph is not None,
        )

    def run(
        self,
        wiki_id: str,
        question: str,
        top_k: int = 5,
    ) -> dict[str, Any]:
        """Execute the agent loop to answer a question.

        Args:
            wiki_id: The wiki slug to query.
            question: The user's natural language question.
            top_k: Number of results per retrieval call.

        Returns:
            A dict with:
            - ``answer`` (str): The composed answer.
            - ``sources`` (list[dict]): Source metadata from retrieved chunks.
            - ``tool_trace`` (list[dict]): Record of tool calls made.
            - ``iterations`` (int): Number of iterations used.
        """
        self._wiki_id = wiki_id
        self._question = question
        self._collected_context = []
        self._tool_trace = []

        logger.info("Agent starting for wiki '%s': %s", wiki_id, question[:60])

        user_message = f"Question: {question}\n\nBegin by searching for relevant information."

        for iteration in range(self._max_iterations):
            tool_call = self._get_tool_call(user_message, iteration)

            if tool_call is None:
                logger.warning("Agent failed to parse tool call, falling back to vector retrieval")
                return self._fallback_vector_retrieval(top_k, iteration)

            tool_name = tool_call["tool"]
            tool_args = tool_call["args"]

            self._tool_trace.append(
                {
                    "iteration": iteration + 1,
                    "tool": tool_name,
                    "args": tool_args,
                }
            )

            logger.info("Agent iteration %d: %s(%s)", iteration + 1, tool_name, tool_args)

            if tool_name == "finish":
                answer = tool_args.get("answer", "")
                return {
                    "answer": answer,
                    "sources": self._build_sources(),
                    "tool_trace": self._tool_trace,
                    "iterations": iteration + 1,
                }

            result = self._execute_tool(tool_name, tool_args, top_k)

            self._collected_context.append(f"[{tool_name} result]: {result}")

            context_summary = "\n".join(self._collected_context[-5:])
            user_message = (
                f"Context so far:\n{context_summary}\n\n"
                f"Original question: {question}\n\n"
                f"Continue researching or call finish with your answer."
            )

        logger.warning("Agent reached max iterations (%d), forcing finish", self._max_iterations)
        fallback_answer = self._compose_fallback_answer()
        return {
            "answer": fallback_answer,
            "sources": self._build_sources(),
            "tool_trace": self._tool_trace,
            "iterations": self._max_iterations,
        }

    def _get_tool_call(
        self,
        user_message: str,
        iteration: int,
    ) -> dict[str, str] | None:
        """Request a tool call from the LLM with retry on parse failure.

        Args:
            user_message: The current conversation context.
            iteration: Current iteration number (for logging).

        Returns:
            A dict with ``tool`` and ``args`` keys, or ``None`` after
            exhausting retries.
        """
        for attempt in range(_MAX_PARSE_RETRIES):
            try:
                response = self._llm.generate(
                    prompt=user_message,
                    system_prompt=_SYSTEM_PROMPT,
                    max_tokens=512,
                    temperature=0.1,
                )

                parsed = self._parse_tool_call(response.strip())
                if parsed:
                    return parsed

                logger.debug(
                    "Parse attempt %d/%d failed for iteration %d: %s",
                    attempt + 1,
                    _MAX_PARSE_RETRIES,
                    iteration + 1,
                    response.strip()[:100],
                )
            except Exception as exc:
                logger.warning(
                    "LLM call attempt %d/%d failed in iteration %d: %s",
                    attempt + 1,
                    _MAX_PARSE_RETRIES,
                    iteration + 1,
                    exc,
                )

        return None

    @staticmethod
    def _parse_tool_call(response: str) -> dict[str, str] | None:
        """Parse a tool call from the LLM response.

        Expects the format ``TOOL_NAME(arg1="value1", arg2="value2")``.

        Args:
            response: Raw LLM response text.

        Returns:
            A dict with ``tool`` (str) and ``args`` (dict) keys,
            or ``None`` if the response cannot be parsed.
        """
        response = response.strip()
        if not response:
            return None

        lines = response.splitlines()
        target_line = ""
        for line in lines:
            line = line.strip()
            if re.match(r"^\w+\(", line):
                target_line = line
                break

        if not target_line:
            return None

        match = _TOOL_PATTERN.match(target_line)
        if not match:
            return None

        tool_name = match.group(1).lower()
        args_str = match.group(2)

        args: dict[str, str] = {}
        for arg_match in _ARG_PATTERN.finditer(args_str):
            args[arg_match.group(1)] = arg_match.group(2)

        valid_tools = {"search", "lookup", "summarize", "finish"}
        if tool_name not in valid_tools:
            return None

        return {"tool": tool_name, "args": args}

    def _execute_tool(
        self,
        tool_name: str,
        args: dict[str, str],
        top_k: int,
    ) -> str:
        """Execute a tool call and return its result.

        Args:
            tool_name: Name of the tool to execute.
            args: Tool arguments dict.
            top_k: Number of results for search operations.

        Returns:
            The tool execution result as a string.
        """
        if tool_name == "search":
            return self._tool_search(args.get("query", ""), top_k)
        elif tool_name == "lookup":
            return self._tool_lookup(args.get("page_title", ""))
        elif tool_name == "summarize":
            return self._tool_summarize(args.get("topic", ""), args.get("context", ""))
        else:
            return f"Unknown tool: {tool_name}"

    def _tool_search(self, query: str, top_k: int) -> str:
        """Search the wiki for relevant pages.

        Args:
            query: Search query string.
            top_k: Number of results to return.

        Returns:
            A formatted string with search results.
        """
        if not query:
            return "Error: search requires a query argument."

        try:
            results = self._retriever.retrieve(self._wiki_id, query, top_k=top_k)
            if not results:
                return f"No results found for query: {query}"

            parts: list[str] = []
            for i, r in enumerate(results, 1):
                title = r.get("metadata", {}).get("page_title", "Unknown")
                text = r.get("text", "")[:300]
                parts.append(f"  {i}. {title}: {text}...")

            return "\n".join(parts)
        except Exception as exc:
            return f"Search error: {exc}"

    def _tool_lookup(self, page_title: str) -> str:
        """Look up detailed information about a specific page.

        Uses the knowledge graph for page metadata and the retriever
        for content retrieval.

        Args:
            page_title: Title of the page to look up.

        Returns:
            Page content or metadata as a string.
        """
        if not page_title:
            return "Error: lookup requires a page_title argument."

        try:
            results = self._retriever.retrieve(self._wiki_id, page_title, top_k=3)
            if results:
                parts: list[str] = [f"Page: {page_title}"]
                for r in results:
                    parts.append(r.get("text", "")[:500])
                return "\n\n".join(parts)

            if self._knowledge_graph:
                meta = self._knowledge_graph.get_page_metadata(self._wiki_id, page_title)
                if meta:
                    summary = meta.get("summary", "")
                    if summary:
                        return f"Page: {page_title}\nSummary: {summary}"

            return f"No detailed content found for page: {page_title}"
        except Exception as exc:
            return f"Lookup error: {exc}"

    def _tool_summarize(self, topic: str, context: str) -> str:
        """Summarize information about a topic given context.

        Args:
            topic: The topic to summarize.
            context: The context to summarize from.

        Returns:
            A summary string.
        """
        if not topic or not context:
            return "Error: summarize requires both topic and context arguments."

        try:
            prompt = f'Summarize the following information about "{topic}":\n\n{context[:2000]}'
            summary = self._llm.generate(
                prompt=prompt,
                system_prompt="Provide a concise, factual summary. Use bullet points if appropriate.",
                max_tokens=512,
                temperature=0.2,
            )
            return summary
        except Exception as exc:
            return f"Summarize error: {exc}"

    def _compose_fallback_answer(self) -> str:
        """Compose an answer from collected context when max iterations reached.

        Returns:
            An answer string composed from the gathered context.
        """
        if self._collected_context:
            context = "\n".join(self._collected_context)
            try:
                prompt = (
                    f"Based on the following research, answer the question: {self._question}\n\n"
                    f"Research:\n{context[:3000]}"
                )
                return self._llm.generate(
                    prompt=prompt,
                    system_prompt="Provide a comprehensive answer based only on the research provided.",
                    max_tokens=1024,
                    temperature=0.3,
                )
            except Exception:
                return context[:1000]

        return f"Unable to answer after {self._max_iterations} iterations. No relevant information was found."

    def _fallback_vector_retrieval(self, top_k: int, iteration: int) -> dict[str, Any]:
        """Fall back to direct vector retrieval when tool parsing fails.

        Args:
            top_k: Number of results to retrieve.
            iteration: Iteration at which failure occurred.

        Returns:
            A result dict with available context.
        """
        logger.info("Falling back to vector-only retrieval after %d iterations", iteration + 1)

        try:
            results = self._retriever.retrieve(self._wiki_id, self._question, top_k=top_k)
            if results:
                self._collected_context.append("\n".join(r.get("text", "")[:500] for r in results))
        except Exception as exc:
            logger.warning("Fallback retrieval failed: %s", exc)

        answer = self._compose_fallback_answer()
        return {
            "answer": answer,
            "sources": self._build_sources(),
            "tool_trace": self._tool_trace,
            "iterations": iteration + 1,
        }

    def _build_sources(self) -> list[dict[str, Any]]:
        """Build source metadata from collected tool trace.

        Returns:
            A list of source dicts with ``page_title`` and
            ``page_url`` keys.
        """
        sources: list[dict[str, Any]] = []
        seen: set = set()

        for trace_entry in self._tool_trace:
            tool = trace_entry.get("tool", "")
            args = trace_entry.get("args", {})

            title = None
            if tool == "search":
                title = args.get("query", "")
            elif tool == "lookup":
                title = args.get("page_title", "")

            if title and title not in seen:
                seen.add(title)
                sources.append(
                    {
                        "page_title": title,
                        "page_url": "",
                    }
                )

        return sources
