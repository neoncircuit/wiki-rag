"""Deterministic scoring for newcomer questions.

No LLM judge is used, so a model never grades its own answers.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from src.evaluation.newcomer_dataset import SPLITS, NewcomerSample
from src.evaluation.pipeline_evaluator import EvaluationReport, PipelineEvaluator
from src.evaluation.retrieval_evaluator import RetrievalEvaluator
from src.utils.logger import get_logger

logger = get_logger(__name__)

# Any: pipeline results are untyped dicts throughout the evaluation package.
QueryFn = Callable[[str, str, int], dict[str, Any]]

_CITATION_RE = re.compile(r"\bsources?:?\s*(\d+(?:\s*(?:,|and|&)\s*\d+)*)", re.IGNORECASE)


def contains_phrase(text: str, phrase: str) -> bool:
    """Return True when any alternative in ``phrase`` appears as whole words.

    Case, hyphens and repeated spaces are ignored.

    Args:
        text: Text to search.
        phrase: Alternatives separated by ``|``.

    Returns:
        Whether at least one alternative is present.
    """

    def normalise(value: str) -> str:
        return " ".join(value.lower().replace("-", " ").split())

    haystack = normalise(text)
    return any(
        re.search(rf"(?<!\w){re.escape(normalise(option))}(?!\w)", haystack)
        for option in phrase.split("|")
        if option.strip()
    )


def cited_titles(answer: str, sources: list[dict[str, Any]]) -> list[str]:
    """Return page titles the answer cites as ``[Source N]``.

    Args:
        answer: Generated answer.
        sources: Pipeline sources in citation order.

    Returns:
        Cited titles without duplicates.
    """
    numbers = [int(n) for match in _CITATION_RE.finditer(answer) for n in re.findall(r"\d+", match.group(1))]
    titles = [str(sources[n - 1].get("page_title", "")) for n in numbers if 1 <= n <= len(sources)]
    return list(dict.fromkeys(titles))


def score_result(sample: NewcomerSample, result: dict[str, Any]) -> dict[str, float]:
    """Score one pipeline result.

    A ``clarify`` question passes only when the result sets
    ``needs_clarification`` and the text offers the expected options.

    Args:
        sample: Newcomer question.
        result: Pipeline result with ``answer`` and ``sources``.

    Returns:
        ``answer_pass`` and ``avoided_source_cited``, plus ``source_hit`` and
        ``mrr`` for questions that expect an answer.
    """
    answer = str(result.get("answer", ""))
    sources = list(result.get("sources", []))
    cited = cited_titles(answer, sources)
    avoided = any(fragment.lower() in title.lower() for fragment in sample.avoid_sources for title in cited)
    text_ok = all(contains_phrase(answer, phrase) for phrase in sample.must_include) and not any(
        contains_phrase(answer, phrase) for phrase in sample.must_not_include
    )
    asked = result.get("needs_clarification") is True
    behaved = asked == (sample.expected_behavior == "clarify")
    scores = {
        "answer_pass": float(text_ok and behaved and not avoided),
        "avoided_source_cited": float(avoided),
    }
    if sample.expected_behavior == "answer":
        retrieval = RetrievalEvaluator().evaluate(
            sample.to_eval_sample(),
            PipelineEvaluator._sources_to_chunks(sources),
        )
        scores["source_hit"] = float(retrieval.source_recall > 0)
        scores["mrr"] = retrieval.mrr
    return scores


def _mean(rows: list[dict[str, float]]) -> dict[str, float]:
    """Average each metric over the rows that report it.

    Args:
        rows: Metric dicts, which may have different keys.

    Returns:
        Mean per metric.
    """
    keys = dict.fromkeys(key for row in rows for key in row)
    values = {key: [row[key] for row in rows if key in row] for key in keys}
    return {key: sum(items) / len(items) for key, items in values.items()}


def analyze_newcomers(
    samples: list[NewcomerSample],
    wiki_id: str,
    query_fn: QueryFn,
    model: str,
    pipeline_mode: str,
    top_k: int = 5,
    repeats: int = 1,
) -> EvaluationReport:
    """Run and score newcomer questions.

    Args:
        samples: Questions to run.
        wiki_id: Wiki slug to query.
        query_fn: Callable ``(wiki_id, question, top_k)``.
        model: Chat model name for the report.
        pipeline_mode: Retrieval mode for the report.
        top_k: Number of chunks to retrieve.
        repeats: Runs per question.  Generation is sampled, so scores are averaged.

    Returns:
        Report whose ``scores_by_difficulty`` holds groups named by split, and by
        split and category, such as ``holdout`` and ``holdout_season``.

    Raises:
        ValueError: If there are no samples or ``repeats`` is below 1.
    """
    if not samples:
        raise ValueError(f"No newcomer questions for wiki_id '{wiki_id}'.")
    if repeats < 1:
        raise ValueError("repeats must be at least 1.")

    rows: list[dict[str, Any]] = []
    for sample in samples:
        runs: list[dict[str, Any]] = []
        for _ in range(repeats):
            start = time.monotonic()
            result = query_fn(wiki_id, sample.question, top_k)
            runs.append(
                {
                    "answer": str(result.get("answer", "")),
                    "source_titles": [str(s.get("page_title", "")) for s in result.get("sources", [])],
                    "scores": score_result(sample, result),
                    "latency_ms": (time.monotonic() - start) * 1000,
                }
            )
        scores = _mean([run["scores"] for run in runs])
        logger.info("Newcomer question %s scored for wiki '%s'", sample.id, wiki_id)
        rows.append(
            {
                "id": sample.id,
                "split": sample.split,
                "category": sample.category,
                "question": sample.question,
                "scores": scores,
                "runs": runs,
            }
        )

    groups: dict[str, dict[str, float]] = {}
    for split in SPLITS:
        members = [row for row in rows if row["split"] == split]
        if members:
            groups[split] = _mean([row["scores"] for row in members])
        for category in sorted({row["category"] for row in members}):
            groups[f"{split}_{category}"] = _mean([row["scores"] for row in members if row["category"] == category])

    now = datetime.now(UTC)
    return EvaluationReport(
        run_id=now.strftime("%Y%m%d_%H%M%S"),
        wiki_id=wiki_id,
        pipeline_mode=pipeline_mode,
        model=model,
        judge_model="none (deterministic)",
        num_samples=len(rows),
        mean_scores=_mean([row["scores"] for row in rows]),
        scores_by_difficulty=groups,
        per_query_results=rows,
        timestamp=now.isoformat(),
    )
