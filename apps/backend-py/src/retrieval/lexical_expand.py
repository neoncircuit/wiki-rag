"""Deterministic retrieval terms for common underspecified wiki phrases.

These expansions do not answer the question.  They add wiki-searchable
synonyms so vague role and event questions can retrieve named pages.
When a match exists, retrieval uses these terms instead of the noisy
original wording.
"""

_LEXICAL_EXPANSIONS: tuple[tuple[str, str], ...] = (
    ("main character", "protagonist"),
    ("main guy", "protagonist"),
    ("main girl", "protagonist"),
    ("defected", "defector"),
    ("old man", "old man"),
    ("loud woman", "obnoxious"),
    ("masked guy", "Front Man"),
    ("first game", "first game rules"),
    ("first season", "season 1"),
    ("glass bridge", "glass stepping stones"),
    ("who won", "Squid Games winner"),
    ("that year's games", "Squid Games winner"),
)


def lexical_retrieval_terms(question: str) -> list[str]:
    """Return wiki-searchable terms for common underspecified phrases.

    Args:
        question: Original user question.

    Returns:
        Extra retrieval strings derived from vague role or event phrases.
    """
    lowered = question.lower()
    extras: list[str] = []
    for phrase, expansion in _LEXICAL_EXPANSIONS:
        if phrase in lowered and expansion not in extras:
            extras.append(expansion)
    return extras
