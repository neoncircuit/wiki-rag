"""LLM judge for scoring RAG response quality.

Provides a judge that uses an LLM to score generated answers on a
0-10 scale across multiple dimensions using rubric prompts.  Falls
back to regex-based score extraction when JSON parsing fails.
"""

from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.evaluation.rubrics import format_rubric
from src.llm.base import BaseLLM


@dataclass
class JudgeResult:
    """Score and reasoning from the LLM judge for a single dimension.

    Attributes:
        score: Integer score on a 0-10 scale.
        reasoning: Brief explanation from the judge.
    """

    score: int
    reasoning: str


class BaseJudge(ABC):
    """Abstract base class for evaluation judges."""

    @abstractmethod
    def score(
        self,
        dimension: str,
        *,
        question: str,
        expected_answer: str = "",
        generated_answer: str = "",
        context: str = "",
        key_facts: list[str] | None = None,
        entity_pairs: dict[str, str] | None = None,
    ) -> JudgeResult:
        """Score a generated answer on the given dimension.

        Args:
            dimension: Evaluation dimension name.
            question: The original question.
            expected_answer: Ground-truth answer.
            generated_answer: The answer to score.
            context: Retrieved context passages.
            key_facts: Atomic facts for completeness scoring.
            entity_pairs: Entity mappings for entity accuracy scoring.

        Returns:
            A :class:`JudgeResult` with score and reasoning.
        """
        ...


class LLMJudge(BaseJudge):
    """LLM-based judge that scores answers using rubric prompts.

    Uses the project's :class:`BaseLLM` interface at temperature 0.0
    for deterministic scoring.

    Attributes:
        llm: The LLM instance used for judging.
    """

    _SCORE_PATTERN = re.compile(r"[Ss]core[\"']?\s*[:=]?\s*(\d+)")
    _MAX_SCORE = 10

    def __init__(self, llm: BaseLLM) -> None:
        """Initialize the judge with an LLM instance.

        Args:
            llm: Any :class:`BaseLLM` implementation (Ollama, Claude, etc.).
        """
        self.llm = llm

    def score(
        self,
        dimension: str,
        *,
        question: str,
        expected_answer: str = "",
        generated_answer: str = "",
        context: str = "",
        key_facts: list[str] | None = None,
        entity_pairs: dict[str, str] | None = None,
    ) -> JudgeResult:
        """Score a generated answer on the given dimension.

        Sends the formatted rubric prompt to the LLM at temperature 0.0,
        then parses the JSON response.  Falls back to regex extraction
        if JSON parsing fails.

        Args:
            dimension: One of the rubric dimension names.
            question: The original question.
            expected_answer: Ground-truth answer.
            generated_answer: The answer to score.
            context: Retrieved context passages.
            key_facts: Atomic facts for completeness scoring.
            entity_pairs: Entity mappings for entity accuracy scoring.

        Returns:
            A :class:`JudgeResult` with score clamped to 0-10.
        """
        prompt = format_rubric(
            dimension,
            question=question,
            expected_answer=expected_answer,
            generated_answer=generated_answer,
            context=context,
            key_facts=key_facts,
            entity_pairs=entity_pairs,
        )

        response = self.llm.generate(
            prompt=prompt,
            system_prompt="You are an expert evaluator. Return ONLY valid JSON.",
            max_tokens=256,
            temperature=0.0,
        )

        return self._parse_response(response)

    def _parse_response(self, response: str) -> JudgeResult:
        """Parse the LLM response into a JudgeResult.

        Attempts JSON parsing first, then falls back to regex-based
        score extraction.

        Args:
            response: Raw text response from the LLM.

        Returns:
            A :class:`JudgeResult` with score clamped to 0-10.
        """
        score = 0
        reasoning = ""

        try:
            data = json.loads(response.strip())
            score = int(data.get("score", 0))
            reasoning = str(data.get("reasoning", ""))
        except (json.JSONDecodeError, ValueError):
            match = self._SCORE_PATTERN.search(response)
            if match:
                score = int(match.group(1))
            reasoning = response.strip()

        score = max(0, min(self._MAX_SCORE, score))
        return JudgeResult(score=score, reasoning=reasoning)
