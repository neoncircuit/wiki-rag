"""Evaluation dataset loading and validation.

Provides structured access to ground-truth evaluation samples stored as
JSONL.  Each sample contains a question, expected answer, key facts,
entity pairs, expected source pages, and metadata for filtering by
difficulty and category.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path


@dataclass
class EvalSample:
    """A single ground-truth evaluation item.

    Attributes:
        question: The natural language question to ask the RAG pipeline.
        expected_answer: The verified correct answer.
        key_facts: Atomic facts that must appear in a complete answer.
        entity_pairs: Mapping of entity references to their correct values.
        expected_sources: Wiki page titles expected in retrieved chunks.
        difficulty: Query complexity tier (``"simple"`` | ``"medium"`` | ``"complex"``).
        category: Topic category (e.g. ``"character"``, ``"plot"``).
        id: Unique identifier.  Auto-generated from the question hash if empty.
    """

    question: str
    expected_answer: str
    key_facts: list[str]
    entity_pairs: dict[str, str]
    expected_sources: list[str]
    difficulty: str
    category: str
    id: str = ""

    def __post_init__(self) -> None:
        if not self.id:
            self.id = hashlib.sha256(self.question.encode()).hexdigest()[:12]

        if self.difficulty not in ("simple", "medium", "complex"):
            msg = f"Invalid difficulty '{self.difficulty}'. Must be simple, medium, or complex."
            raise ValueError(msg)

        if not self.question.strip():
            msg = "Question must not be empty."
            raise ValueError(msg)

        if not self.expected_answer.strip():
            msg = "Expected answer must not be empty."
            raise ValueError(msg)


class EvalDataset:
    """Loads and validates a JSONL evaluation dataset.

    Attributes:
        path: Filesystem path to the JSONL file.
        samples: Ordered list of validated :class:`EvalSample` instances.
        content_hash: SHA-256 hex digest of the raw file contents.
    """

    _REQUIRED_FIELDS = {
        "question",
        "expected_answer",
        "key_facts",
        "entity_pairs",
        "expected_sources",
        "difficulty",
        "category",
    }

    def __init__(self, path: str | Path) -> None:
        """Load and validate the dataset from a JSONL file.

        Args:
            path: Path to the JSONL evaluation dataset.

        Raises:
            FileNotFoundError: If the file does not exist.
            ValueError: If any sample is missing required fields or has
                invalid values.
        """
        self.path = Path(path)
        if not self.path.exists():
            msg = f"Eval dataset not found: {self.path}"
            raise FileNotFoundError(msg)

        raw = self.path.read_text(encoding="utf-8")
        self.content_hash = hashlib.sha256(raw.encode()).hexdigest()

        self.samples: list[EvalSample] = []
        for line_num, line in enumerate(raw.splitlines(), start=1):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                msg = f"Line {line_num}: invalid JSON -- {exc}"
                raise ValueError(msg) from exc

            missing = self._REQUIRED_FIELDS - set(obj.keys())
            if missing:
                msg = f"Line {line_num}: missing fields {sorted(missing)}"
                raise ValueError(msg)

            self.samples.append(
                EvalSample(
                    question=obj["question"],
                    expected_answer=obj["expected_answer"],
                    key_facts=obj["key_facts"],
                    entity_pairs=obj["entity_pairs"],
                    expected_sources=obj["expected_sources"],
                    difficulty=obj["difficulty"],
                    category=obj["category"],
                    id=obj.get("id", ""),
                )
            )

    def __len__(self) -> int:
        return len(self.samples)

    def __iter__(self) -> Iterator[EvalSample]:
        return iter(self.samples)

    def get_by_id(self, sample_id: str) -> EvalSample | None:
        """Retrieve a sample by its identifier.

        Args:
            sample_id: The ``id`` field to search for.

        Returns:
            The matching :class:`EvalSample`, or ``None`` if not found.
        """
        for sample in self.samples:
            if sample.id == sample_id:
                return sample
        return None

    def filter_by_difficulty(self, difficulty: str) -> list[EvalSample]:
        """Return samples matching the given difficulty tier.

        Args:
            difficulty: One of ``"simple"``, ``"medium"``, or ``"complex"``.

        Returns:
            Filtered list of matching samples.
        """
        return [s for s in self.samples if s.difficulty == difficulty]

    def filter_by_category(self, category: str) -> list[EvalSample]:
        """Return samples matching the given category.

        Args:
            category: Category label to match (e.g. ``"character"``).

        Returns:
            Filtered list of matching samples.
        """
        return [s for s in self.samples if s.category == category]
