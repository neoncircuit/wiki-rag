"""Newcomer question dataset loading.

Each JSONL row is a question from someone who has never seen the show.
Rows are marked ``tune`` or ``holdout``.  Holdout rows must never guide
retrieval, prompt, or configuration changes.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

from src.evaluation.dataset import EvalSample
from src.utils.paths import config_path, data_path

SPLITS = ("tune", "holdout")
BEHAVIORS = ("answer", "clarify")


@dataclass
class NewcomerSample:
    """One newcomer question with deterministic scoring rules.

    Attributes:
        id: Unique question identifier.
        wiki_id: Wiki slug this question belongs to.
        split: ``tune`` or ``holdout``.
        category: Topic label, such as ``season`` or ``ambiguous``.
        question: Question text sent to the pipeline.
        expected_behavior: ``answer``, or ``clarify`` when the correct
            response is a clarifying question.
        expected_sources: Acceptable page titles.  Any one is enough.
        must_include: Phrases the answer must contain.  Alternatives within
            one entry are separated by ``|``.
        must_not_include: Phrases that show a wrong answer.
        avoid_sources: Title fragments of pages the answer must not cite,
            such as spin-off pages.
    """

    id: str
    wiki_id: str
    split: str
    category: str
    question: str
    expected_behavior: str
    expected_sources: list[str]
    must_include: list[str]
    must_not_include: list[str] = field(default_factory=list)
    avoid_sources: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        for name in ("id", "wiki_id", "category", "question"):
            if not str(getattr(self, name)).strip():
                raise ValueError(f"{name} must not be empty.")
        if self.split not in SPLITS:
            raise ValueError(f"Invalid split '{self.split}'. Must be one of {SPLITS}.")
        if self.expected_behavior not in BEHAVIORS:
            raise ValueError(f"Invalid expected_behavior '{self.expected_behavior}'. Must be one of {BEHAVIORS}.")
        if self.expected_behavior == "answer" and not self.expected_sources:
            raise ValueError("expected_sources must not be empty when an answer is expected.")
        if not self.must_include:
            raise ValueError("must_include must not be empty.")

    def to_eval_sample(self) -> EvalSample:
        """Convert to an :class:`EvalSample` for the retrieval evaluator.

        Returns:
            Evaluation sample carrying the question and acceptable sources.
        """
        return EvalSample(
            id=self.id,
            question=self.question,
            expected_answer="; ".join(self.must_include),
            key_facts=[],
            entity_pairs={},
            expected_sources=list(self.expected_sources),
            difficulty="simple",
            category=self.category,
        )


class NewcomerDataset:
    """Loads and validates a JSONL newcomer dataset.

    Attributes:
        path: Filesystem path to the JSONL file.
        samples: Ordered list of validated questions.
        content_hash: SHA-256 hex digest of the raw file contents.
    """

    _REQUIRED_FIELDS = {
        "id",
        "wiki_id",
        "split",
        "category",
        "question",
        "expected_behavior",
        "expected_sources",
        "must_include",
    }
    _OPTIONAL_FIELDS = {"must_not_include", "avoid_sources"}

    def __init__(self, path: str | Path) -> None:
        """Load and validate newcomer questions from a JSONL file.

        Args:
            path: Path to the newcomer dataset.

        Raises:
            FileNotFoundError: If the file does not exist.
            ValueError: If a row is invalid or an id is repeated.
        """
        self.path = Path(path)
        if not self.path.exists():
            raise FileNotFoundError(f"Newcomer eval dataset not found: {self.path}")
        raw = self.path.read_text(encoding="utf-8")
        self.content_hash = hashlib.sha256(raw.encode()).hexdigest()
        self.samples: list[NewcomerSample] = []
        seen: set[str] = set()
        for line_num, line in enumerate(raw.splitlines(), start=1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Line {line_num}: invalid JSON -- {exc}") from exc
            missing = self._REQUIRED_FIELDS - set(row)
            unknown = set(row) - self._REQUIRED_FIELDS - self._OPTIONAL_FIELDS
            if missing or unknown:
                raise ValueError(f"Line {line_num}: missing fields {sorted(missing)}, unknown {sorted(unknown)}")
            try:
                sample = NewcomerSample(**row)
            except ValueError as exc:
                raise ValueError(f"Line {line_num}: {exc}") from exc
            if sample.id in seen:
                raise ValueError(f"Line {line_num}: duplicate id '{sample.id}'")
            seen.add(sample.id)
            self.samples.append(sample)

    def __len__(self) -> int:
        return len(self.samples)

    def for_wiki(self, wiki_id: str, split: str | None = None) -> list[NewcomerSample]:
        """Return questions for one wiki, optionally from one split.

        Args:
            wiki_id: Wiki slug to keep.
            split: ``tune``, ``holdout``, or ``None`` for both.

        Returns:
            Matching questions in file order.
        """
        return [s for s in self.samples if s.wiki_id == wiki_id and split in (None, s.split)]


def resolve_newcomer_dataset_path(wiki_id: str) -> Path:
    """Resolve the newcomer dataset path for a wiki.

    Looks in ``data/eval/`` first, then in the bundled ``config/eval/``.

    Args:
        wiki_id: Wiki slug.

    Returns:
        Path to the first existing dataset.

    Raises:
        FileNotFoundError: If no candidate file exists.
    """
    names = dict.fromkeys((f"{wiki_id}_newcomer.jsonl", f"{wiki_id.replace('-', '_')}_newcomer.jsonl"))
    candidates = [path for name in names for path in (data_path("eval", name), config_path("eval", name))]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    raise FileNotFoundError(f"No newcomer eval dataset for '{wiki_id}'. Tried: {[str(p) for p in candidates]}")
