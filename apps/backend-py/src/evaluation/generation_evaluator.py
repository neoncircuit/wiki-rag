"""Generation quality evaluator.

Scores RAG-generated answers across multiple dimensions using both
LLM-as-judge (faithfulness, relevance, completeness, entity accuracy)
and deterministic metrics (entity exact match, key fact coverage).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from src.evaluation.dataset import EvalSample
from src.evaluation.judge import BaseJudge


@dataclass
class GenerationResult:
    """Metrics from evaluating generation for a single query.

    Attributes:
        question_id: Identifier of the evaluated sample.
        faithfulness: LLM-judged score (0-10) for context grounding.
        relevance: LLM-judged score (0-10) for question relevance.
        completeness: LLM-judged score (0-10) for key fact coverage.
        entity_accuracy_llm: LLM-judged score (0-10) for entity correctness.
        entity_accuracy_exact: Deterministic score (0-1) for entity matching.
        key_fact_coverage: Deterministic score (0-1) for fact presence.
        dimension_reasoning: LLM reasoning per dimension.
    """

    question_id: str
    faithfulness: int = 0
    relevance: int = 0
    completeness: int = 0
    entity_accuracy_llm: int = 0
    entity_accuracy_exact: float = 0.0
    key_fact_coverage: float = 0.0
    dimension_reasoning: dict[str, str] = field(default_factory=dict)


class GenerationEvaluator:
    """Evaluates generated answer quality across multiple dimensions.

    Uses an LLM judge for subjective dimensions and deterministic
    string matching for entity accuracy and key fact coverage.

    Attributes:
        judge: The :class:`BaseJudge` used for LLM-scored dimensions.
    """

    _JUDGE_DIMENSIONS = ("faithfulness", "relevance", "completeness", "entity_accuracy")

    def __init__(self, judge: BaseJudge) -> None:
        """Initialize with an LLM judge instance.

        Args:
            judge: Any :class:`BaseJudge` implementation.
        """
        self.judge = judge

    def evaluate(
        self,
        sample: EvalSample,
        generated_answer: str,
        context: str = "",
    ) -> GenerationResult:
        """Evaluate a generated answer for a single sample.

        Args:
            sample: The ground-truth evaluation sample.
            generated_answer: The answer produced by the RAG pipeline.
            context: The retrieved context that was given to the LLM.

        Returns:
            A :class:`GenerationResult` with all dimension scores.
        """
        reasoning: dict[str, str] = {}
        scores: dict[str, int] = {}

        for dim in self._JUDGE_DIMENSIONS:
            result = self.judge.score(
                dim,
                question=sample.question,
                expected_answer=sample.expected_answer,
                generated_answer=generated_answer,
                context=context,
                key_facts=sample.key_facts,
                entity_pairs=sample.entity_pairs,
            )
            scores[dim] = result.score
            reasoning[dim] = result.reasoning

        entity_exact = self._compute_entity_accuracy_exact(
            sample.entity_pairs,
            generated_answer,
        )
        fact_coverage = self._compute_key_fact_coverage(
            sample.key_facts,
            generated_answer,
        )

        return GenerationResult(
            question_id=sample.id,
            faithfulness=scores.get("faithfulness", 0),
            relevance=scores.get("relevance", 0),
            completeness=scores.get("completeness", 0),
            entity_accuracy_llm=scores.get("entity_accuracy", 0),
            entity_accuracy_exact=entity_exact,
            key_fact_coverage=fact_coverage,
            dimension_reasoning=reasoning,
        )

    @staticmethod
    def _compute_entity_accuracy_exact(
        entity_pairs: dict[str, str],
        generated_answer: str,
    ) -> float:
        """Compute deterministic entity accuracy via string matching.

        Checks whether each entity value appears in the generated answer.

        Args:
            entity_pairs: Mapping of entity references to correct values.
            generated_answer: The answer to check.

        Returns:
            Fraction of entity values found in the answer (0-1).
        """
        if not entity_pairs:
            return 1.0

        answer_lower = generated_answer.lower()
        found = sum(1 for value in entity_pairs.values() if value.lower() in answer_lower)
        return found / len(entity_pairs)

    @staticmethod
    def _compute_key_fact_coverage(
        key_facts: list[str],
        generated_answer: str,
    ) -> float:
        """Compute key fact coverage via substring matching.

        Checks whether each key fact (or significant portions of it)
        appears in the generated answer.

        Args:
            key_facts: List of atomic facts that should be present.
            generated_answer: The answer to check.

        Returns:
            Fraction of key facts found in the answer (0-1).
        """
        if not key_facts:
            return 1.0

        answer_lower = generated_answer.lower()
        found = 0
        for fact in key_facts:
            fact_lower = fact.lower()
            words = fact_lower.split()
            if len(words) <= 3:
                if fact_lower in answer_lower:
                    found += 1
            else:
                matching_words = sum(1 for w in words if w in answer_lower)
                if matching_words / len(words) >= 0.6:
                    found += 1

        return found / len(key_facts)
