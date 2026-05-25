"""Scoring rubric prompts for each evaluation dimension.

Each rubric instructs the LLM judge to score on a 0-10 integer scale
with explicit anchor points.  All rubrics return a JSON object with
``score`` and ``reasoning`` fields.
"""

from __future__ import annotations

FAITHFULNESS_RUBRIC = """\
You are an expert evaluator for a question-answering system.
Score the following on a scale of 0-10 for FAITHFULNESS.

Faithfulness measures whether the generated answer is grounded in the \
provided context.  Every claim in the answer must be directly supported \
by the context passages.

Scoring guide:
- 0: Answer contains facts not present in the context (hallucination).
- 3: Several claims lack support in the context.
- 5: Mostly grounded but includes minor unsupported details.
- 7: Nearly all claims are supported, with one or two ambiguous ones.
- 10: Every claim in the answer is directly supported by the context.

Question: {question}
Expected Answer: {expected_answer}
Generated Answer: {generated_answer}
Retrieved Context: {context}

Return ONLY a JSON object: {{"score": <int 0-10>, "reasoning": "<brief explanation>"}}
"""

RELEVANCE_RUBRIC = """\
You are an expert evaluator for a question-answering system.
Score the following on a scale of 0-10 for RELEVANCE.

Relevance measures whether the generated answer actually responds to \
the question asked, regardless of factual correctness.

Scoring guide:
- 0: Completely off-topic or unrelated to the question.
- 3: Tangentially related but does not address the core question.
- 5: Partially addresses the question but misses key aspects.
- 7: Addresses most of the question with minor gaps.
- 10: Directly and completely answers the question.

Question: {question}
Expected Answer: {expected_answer}
Generated Answer: {generated_answer}

Return ONLY a JSON object: {{"score": <int 0-10>, "reasoning": "<brief explanation>"}}
"""

COMPLETENESS_RUBRIC = """\
You are an expert evaluator for a question-answering system.
Score the following on a scale of 0-10 for COMPLETENESS.

Completeness measures how many of the key facts from the expected \
answer are covered in the generated answer.

Key Facts that should be present:
{key_facts}

Scoring guide:
- 0: None of the key facts are present.
- 3: Only one or two key facts are covered.
- 5: About half the key facts are covered.
- 7: Most key facts are present, missing one or two.
- 10: All key facts are present with correct detail.

Question: {question}
Generated Answer: {generated_answer}

Return ONLY a JSON object: {{"score": <int 0-10>, "reasoning": "<brief explanation>"}}
"""

ENTITY_ACCURACY_RUBRIC = """\
You are an expert evaluator for a question-answering system.
Score the following on a scale of 0-10 for ENTITY ACCURACY.

Entity Accuracy measures whether named entities (characters, numbers, \
places, relationships) are correctly identified and attributed in the \
generated answer.

Expected entity mappings:
{entity_pairs}

Scoring guide:
- 0: All entities are wrong, swapped, or fabricated.
- 3: Most entities are wrong with only one or two correct.
- 5: Some entities correct, some wrong or conflated.
- 7: Most entities correct with one minor error.
- 10: All entities are correctly identified and attributed.

Question: {question}
Generated Answer: {generated_answer}

Return ONLY a JSON object: {{{{"score": <int 0-10>, "reasoning": "<brief explanation>"}}}}
"""

RUBRICS = {
    "faithfulness": FAITHFULNESS_RUBRIC,
    "relevance": RELEVANCE_RUBRIC,
    "completeness": COMPLETENESS_RUBRIC,
    "entity_accuracy": ENTITY_ACCURACY_RUBRIC,
}


def format_rubric(
    dimension: str,
    *,
    question: str,
    expected_answer: str = "",
    generated_answer: str = "",
    context: str = "",
    key_facts: list[str] | None = None,
    entity_pairs: dict[str, str] | None = None,
) -> str:
    """Format a rubric prompt template with the given values.

    Args:
        dimension: One of ``"faithfulness"``, ``"relevance"``,
            ``"completeness"``, or ``"entity_accuracy"``.
        question: The original question.
        expected_answer: The ground-truth answer.
        generated_answer: The answer produced by the RAG pipeline.
        context: The retrieved context passages.
        key_facts: List of atomic facts for the completeness rubric.
        entity_pairs: Entity-to-value mappings for the entity accuracy rubric.

    Returns:
        Formatted rubric prompt string.

    Raises:
        ValueError: If the dimension is not recognized.
    """
    if dimension not in RUBRICS:
        msg = f"Unknown dimension '{dimension}'. Must be one of {list(RUBRICS)}"
        raise ValueError(msg)

    template = RUBRICS[dimension]
    facts_str = "\n".join(f"- {f}" for f in (key_facts or []))
    pairs_str = "\n".join(f"- {k} -> {v}" for k, v in (entity_pairs or {}).items())

    return template.format(
        question=question,
        expected_answer=expected_answer,
        generated_answer=generated_answer,
        context=context,
        key_facts=facts_str,
        entity_pairs=pairs_str,
    )
