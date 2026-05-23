"""Feedback loop for capturing query interactions and extracting concepts.

Records each query-answer interaction to a JSONL file for analysis
and extracts key concepts from answers to enrich the knowledge graph.
"""

import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.utils.logger import get_logger

logger = get_logger(__name__)

_DEFAULT_FEEDBACK_DIR = Path("data/feedback")
_DEFAULT_FEEDBACK_FILE = _DEFAULT_FEEDBACK_DIR / "feedback.jsonl"

_CONCEPT_EXTRACTION_PROMPT = (
    "Extract the key concepts, entities, and topics mentioned in the "
    "following text. Return them as a JSON array of lowercase strings. "
    "Only include specific nouns, names, and technical terms -- exclude "
    "common words and generic descriptions. If no concepts are found, "
    "return an empty array.\n\n"
    "Text:\n{text}"
)


class FeedbackLoop:
    """Captures RAG query interactions and extracts concepts for enrichment.

    Each call to ``record_interaction()`` appends a JSONL record to a
    persistent file and optionally extracts concepts from the answer
    text via the configured LLM.  Extracted concepts are stored in the
    knowledge graph for future retrieval enhancement.

    Args:
        llm: An LLM provider instance for concept extraction.
            If ``None``, concept extraction is skipped and only
            JSONL recording occurs.
        knowledge_graph: An optional ``KnowledgeGraph`` instance.
            When provided, extracted concepts are written to the
            ``concept_mentions`` table.
        feedback_file: Path to the JSONL file.  Defaults to
            ``data/feedback/feedback.jsonl``.
    """

    def __init__(
        self,
        llm: Optional[Any] = None,
        knowledge_graph: Optional[Any] = None,
        feedback_file: Optional[Path] = None,
    ) -> None:
        self._llm = llm
        self._knowledge_graph = knowledge_graph
        self._feedback_file = Path(feedback_file) if feedback_file else _DEFAULT_FEEDBACK_FILE
        self._feedback_file.parent.mkdir(parents=True, exist_ok=True)
        logger.info("FeedbackLoop initialised (file=%s, concept_extraction=%s)",
                     self._feedback_file, llm is not None)

    def record_interaction(
        self,
        query: str,
        wiki_id: str,
        answer: str,
        sources: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Record a query-answer interaction and extract concepts.

        Appends a JSONL record containing the query, wiki ID, answer,
        sources, and timestamp.  If an LLM and knowledge graph are
        configured, extracts concepts from the answer and stores them.

        Args:
            query: The user's natural language question.
            wiki_id: The wiki slug that was queried.
            answer: The LLM-generated answer.
            sources: Optional list of source chunk dicts with metadata.

        Returns:
            A dict with:
            - ``recorded`` (bool): Whether the interaction was persisted.
            - ``concepts`` (list[str]): Extracted concepts (empty if
              extraction is disabled or fails).
            - ``feedback_file`` (str): Path to the JSONL file.
        """
        timestamp = datetime.now(timezone.utc).isoformat()
        source_titles = []
        if sources:
            source_titles = [
                s.get("page_title", "Unknown") for s in sources if s.get("page_title")
            ]

        record: Dict[str, Any] = {
            "timestamp": timestamp,
            "wiki_id": wiki_id,
            "query": query,
            "answer": answer,
            "source_titles": source_titles,
            "source_count": len(sources) if sources else 0,
        }

        try:
            with open(self._feedback_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
            logger.debug("Recorded interaction to %s", self._feedback_file)
        except OSError as exc:
            logger.error("Failed to write feedback record: %s", exc)
            return {
                "recorded": False,
                "concepts": [],
                "feedback_file": str(self._feedback_file),
            }

        if self._llm and self._knowledge_graph:
            thread = threading.Thread(
                target=self._enrich_background,
                args=(wiki_id, source_titles, query, answer),
                daemon=True,
            )
            thread.start()

        return {
            "recorded": True,
            "feedback_file": str(self._feedback_file),
        }

    def _enrich_background(
        self,
        wiki_id: str,
        source_titles: List[str],
        query: str,
        answer: str,
    ) -> None:
        """Run concept extraction and storage in a background daemon thread.

        Called via ``threading.Thread`` so it does not block query responses.

        Args:
            wiki_id: The wiki slug.
            source_titles: Source page titles from the interaction.
            query: The user's question.
            answer: The LLM-generated answer.
        """
        concepts = self._extract_concepts(query, answer)
        if concepts:
            self._store_concepts(wiki_id, source_titles, concepts)

    def _extract_concepts(self, query: str, answer: str) -> List[str]:
        """Extract key concepts from the query and answer using the LLM.

        Combines the query and answer into a single text for extraction.
        Falls back to an empty list on any failure.

        Args:
            query: The user's question.
            answer: The LLM-generated answer.

        Returns:
            A deduplicated list of extracted concept strings.
        """
        if not self._llm:
            return []

        combined_text = f"Question: {query}\nAnswer: {answer}"

        try:
            prompt = _CONCEPT_EXTRACTION_PROMPT.format(text=combined_text)
            response = self._llm.generate(
                prompt=prompt,
                system_prompt="You are a concept extraction assistant. "
                             "Return only a JSON array of strings, nothing else.",
                max_tokens=256,
                temperature=0.0,
            )

            concepts = self._parse_concepts(response)
            logger.info("Extracted %d concepts from interaction", len(concepts))
            return concepts
        except Exception as exc:
            logger.warning("Concept extraction failed: %s", exc)
            return []

    @staticmethod
    def _parse_concepts(response: str) -> List[str]:
        """Parse concept list from an LLM response.

        Handles JSON array format and falls back to splitting by
        newlines if JSON parsing fails.

        Args:
            response: Raw LLM response text.

        Returns:
            A deduplicated list of cleaned concept strings.
        """
        text = response.strip()

        try:
            parsed = json.loads(text)
            if isinstance(parsed, list):
                items = [str(item).strip().lower() for item in parsed]
            else:
                items = [text.lower()]
        except json.JSONDecodeError:
            items = [line.strip().lower() for line in text.splitlines() if line.strip()]

        seen = set()
        deduped: List[str] = []
        for item in items:
            item = item.strip("[]\",'. ")
            if len(item) < 2 or item in seen:
                continue
            seen.add(item)
            deduped.append(item)

        return deduped

    def _store_concepts(
        self,
        wiki_id: str,
        source_titles: List[str],
        concepts: List[str],
    ) -> None:
        """Store extracted concepts in the knowledge graph.

        For each source page, upserts the extracted concepts into the
        ``concept_mentions`` table.

        Args:
            wiki_id: The wiki slug.
            source_titles: List of source page titles from the interaction.
            concepts: List of extracted concept strings.
        """
        if not self._knowledge_graph:
            return

        if not source_titles:
            logger.debug("No source titles to associate concepts with")
            return

        try:
            for title in source_titles:
                for concept in concepts:
                    self._knowledge_graph.upsert_concept(wiki_id, title, concept)
            logger.info(
                "Stored %d concepts for %d pages in wiki '%s'",
                len(concepts), len(source_titles), wiki_id,
            )
        except Exception as exc:
            logger.warning("Failed to store concepts in knowledge graph: %s", exc)

    def get_recent_interactions(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Read recent interactions from the feedback file.

        Reads the last ``limit`` records from the JSONL file in
        reverse chronological order.

        Args:
            limit: Maximum number of records to return.

        Returns:
            A list of interaction dicts, newest first.
        """
        if not self._feedback_file.exists():
            return []

        try:
            with open(self._feedback_file, "r", encoding="utf-8") as f:
                lines = f.readlines()

            records: List[Dict[str, Any]] = []
            for line in reversed(lines):
                line = line.strip()
                if not line:
                    continue
                try:
                    records.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
                if len(records) >= limit:
                    break

            return records
        except OSError as exc:
            logger.error("Failed to read feedback file: %s", exc)
            return []
