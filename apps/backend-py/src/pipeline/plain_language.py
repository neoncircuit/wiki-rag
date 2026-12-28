"""Make answers readable for newcomers.

Term explanations come from per-wiki configuration, so this module holds
no facts about any particular wiki.  They are added after generation
so they cannot distract the model and appear every time a term is used.
"""

from __future__ import annotations

import re
from typing import Any

LIST_NOTE = (
    "The question asks for a list. Name every person the context supports, not only one. "
    "Unless the context says the list is complete, start with 'The sources mention' and end by "
    "saying that there may be others."
)

_LIST_RE = re.compile(
    r"\bwho\s+(?:all\s+)?(?:die[sd]?|survive[sd]?|(?:is|was|are|were|gets?|got)\s+(?:killed|eliminated))\b"
    r"|\b(?:which|what)\s+(?:players|characters|contestants)\b"
    r"|\b(?:list|name)\s+(?:all|every|the)\b",
    re.IGNORECASE,
)


def load_glossary(config: dict[str, Any] | None) -> dict[str, str]:
    """Read the term explanations configured for a wiki.

    Args:
        config: Merged wiki configuration, or ``None``.

    Returns:
        Explanation per term, empty when none are configured.
    """
    return {str(term): str(text).strip() for term, text in ((config or {}).get("glossary") or {}).items()}


def _mentions(text: str, term: str) -> bool:
    """Return True when a term appears as whole words.

    Args:
        text: Text to search.
        term: Wiki term.

    Returns:
        Whether the term is present, ignoring case.
    """
    return re.search(rf"(?<!\w){re.escape(term)}(?!\w)", text, re.IGNORECASE) is not None


def explain_terms(answer: str, question: str, glossary: dict[str, str]) -> str:
    """Add explanations for wiki terms the answer uses.

    A term the user wrote in the question is not explained.

    Args:
        answer: Generated answer.
        question: User question.
        glossary: Explanation per term.

    Returns:
        The answer, followed by the explanations when any are needed.
    """
    lines = [
        f"- {term}: {meaning}"
        for term, meaning in glossary.items()
        if _mentions(answer, term) and not _mentions(question, term)
    ]
    if not lines:
        return answer
    return "\n".join([answer.rstrip(), "", "Terms used:", *lines])


def list_note(question: str) -> str:
    """Return a completeness note when the question asks for a list of people.

    Args:
        question: User question.

    Returns:
        Prompt instruction, or an empty string.
    """
    return LIST_NOTE if _LIST_RE.search(question) else ""
