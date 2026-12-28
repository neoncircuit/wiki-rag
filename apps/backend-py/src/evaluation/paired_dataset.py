"""Paired specific-vs-vague evaluation dataset loading.

Each JSONL row describes one information need with a detailed prompt
and an underspecified prompt that should retrieve the same wiki pages.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

from src.evaluation.dataset import EvalSample
from src.utils.paths import config_path, data_path


@dataclass
class PairedEvalSample:
    """One information need expressed as a specific and a vague question.

    Attributes:
        id: Unique pair identifier.
        wiki_id: Wiki slug this pair belongs to.
        specific_question: Detailed prompt naming entities or constraints.
        vague_question: Underspecified prompt for the same information need.
        expected_sources: Wiki page titles expected for both prompts.
        expected_answer: Ground-truth answer used by generation scoring.
        key_facts: Atomic facts a complete answer should cover.
        entity_pairs: Entity-to-value mappings for exact-match scoring.
        difficulty: Query complexity tier.
        category: Topic category label.
    """

    id: str
    wiki_id: str
    specific_question: str
    vague_question: str
    expected_sources: list[str]
    expected_answer: str = "See expected sources."
    key_facts: list[str] = field(default_factory=list)
    entity_pairs: dict[str, str] = field(default_factory=dict)
    difficulty: str = "simple"
    category: str = "paired"

    def __post_init__(self) -> None:
        if not self.id.strip():
            digest = f"{self.specific_question}|{self.vague_question}"
            self.id = hashlib.sha256(digest.encode()).hexdigest()[:12]
        if not self.wiki_id.strip():
            raise ValueError("wiki_id must not be empty.")
        if not self.specific_question.strip() or not self.vague_question.strip():
            raise ValueError("specific_question and vague_question must not be empty.")
        if self.specific_question.strip() == self.vague_question.strip():
            raise ValueError("specific_question and vague_question must differ.")
        if not self.expected_sources:
            raise ValueError("expected_sources must not be empty.")
        if self.difficulty not in ("simple", "medium", "complex"):
            raise ValueError(f"Invalid difficulty '{self.difficulty}'.")
        if not self.expected_answer.strip():
            raise ValueError("expected_answer must not be empty.")

    def to_eval_sample(self, variant: str) -> EvalSample:
        """Convert one side of the pair into an :class:`EvalSample`.

        Args:
            variant: ``"specific"`` or ``"vague"``.

        Returns:
            An evaluation sample using the selected question text.

        Raises:
            ValueError: If ``variant`` is not recognised.
        """
        if variant == "specific":
            question = self.specific_question
        elif variant == "vague":
            question = self.vague_question
        else:
            raise ValueError(f"Unknown variant '{variant}'.")
        return EvalSample(
            id=f"{self.id}:{variant}",
            question=question,
            expected_answer=self.expected_answer,
            key_facts=list(self.key_facts),
            entity_pairs=dict(self.entity_pairs),
            expected_sources=list(self.expected_sources),
            difficulty=self.difficulty,
            category=self.category,
        )


class PairedDataset:
    """Loads and validates a JSONL paired evaluation dataset.

    Attributes:
        path: Filesystem path to the JSONL file.
        samples: Ordered list of validated pairs.
        content_hash: SHA-256 hex digest of the raw file contents.
    """

    _REQUIRED_FIELDS = {
        "wiki_id",
        "specific_question",
        "vague_question",
        "expected_sources",
    }

    def __init__(self, path: str | Path) -> None:
        """Load and validate paired samples from a JSONL file.

        Args:
            path: Path to the paired JSONL dataset.

        Raises:
            FileNotFoundError: If the file does not exist.
            ValueError: If a row is invalid.
        """
        self.path = Path(path)
        if not self.path.exists():
            raise FileNotFoundError(f"Paired eval dataset not found: {self.path}")

        raw = self.path.read_text(encoding="utf-8")
        self.content_hash = hashlib.sha256(raw.encode()).hexdigest()
        self.samples: list[PairedEvalSample] = []

        for line_num, line in enumerate(raw.splitlines(), start=1):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Line {line_num}: invalid JSON -- {exc}") from exc
            missing = self._REQUIRED_FIELDS - set(obj.keys())
            if missing:
                raise ValueError(f"Line {line_num}: missing fields {sorted(missing)}")
            self.samples.append(
                PairedEvalSample(
                    id=str(obj.get("id", "")),
                    wiki_id=str(obj["wiki_id"]),
                    specific_question=str(obj["specific_question"]),
                    vague_question=str(obj["vague_question"]),
                    expected_sources=list(obj["expected_sources"]),
                    expected_answer=str(obj.get("expected_answer", "See expected sources.")),
                    key_facts=list(obj.get("key_facts", [])),
                    entity_pairs=dict(obj.get("entity_pairs", {})),
                    difficulty=str(obj.get("difficulty", "simple")),
                    category=str(obj.get("category", "paired")),
                )
            )

    def __len__(self) -> int:
        return len(self.samples)

    def __iter__(self) -> Iterator[PairedEvalSample]:
        return iter(self.samples)

    def for_wiki(self, wiki_id: str) -> list[PairedEvalSample]:
        """Return pairs that belong to ``wiki_id``.

        Args:
            wiki_id: Wiki slug to keep.

        Returns:
            Pairs whose ``wiki_id`` matches exactly.
        """
        return [sample for sample in self.samples if sample.wiki_id == wiki_id]


def resolve_paired_dataset_path(wiki_id: str) -> Path:
    """Resolve the paired dataset path for a wiki.

    Search order:
    1. ``data/eval/{wiki_id}_paired.jsonl`` and hyphen/underscore variants
    2. Bundled ``apps/backend-py/config/eval/{wiki_id}_paired.jsonl``

    Args:
        wiki_id: Wiki slug, which may contain hyphens or underscores.

    Returns:
        Path to the first existing paired dataset.

    Raises:
        FileNotFoundError: If no candidate file exists.
    """
    names = [
        f"{wiki_id}_paired.jsonl",
        f"{wiki_id.replace('-', '_')}_paired.jsonl",
        f"{wiki_id.replace('_', '-')}_paired.jsonl",
    ]
    candidates: list[Path] = []
    for name in names:
        candidates.append(data_path("eval", name))
        candidates.append(config_path("eval", name))
    for candidate in candidates:
        if candidate.exists():
            return candidate
    tried = [str(path) for path in candidates]
    raise FileNotFoundError(f"No paired eval dataset found for '{wiki_id}'. Tried: {tried}")
