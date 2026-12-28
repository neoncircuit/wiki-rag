"""Clarifying questions for prompts that could mean several events.

Options come from the per-wiki season catalog, never from the model.
"""

from __future__ import annotations

import re

from src.pipeline.edition_scope import (
    AMBIGUOUS_EDITION_ANSWER,
    is_ambiguous_edition_question,
    named_editions,
    named_years,
)
from src.pipeline.season_catalog import SeasonCatalog, named_seasons

_WHICH = r"(?:first|second|third|last|final|latest|previous|prior|earlier|next|original)"
_ONE_RE = re.compile(rf"\bthe\s+{_WHICH}\s+one\s*[?.!]*\s*$", re.IGNORECASE)
# "Which game was the first one?" already says what "one" is.
_ANTECEDENT_RE = re.compile(r"\b(?:games?|rounds?|episodes?|players?|characters?|guards?)\b", re.IGNORECASE)
_EVENT_RE = re.compile(
    rf"\b(?:the\s+)?{_WHICH}\s+(?:\w+\s+)?(?:competition|tournament|contest|edition)\b|\blast\s+year(?:'s)?\b",
    re.IGNORECASE,
)
# "The last games" can also mean the closing rounds, so an outcome word is needed.
_GAMES_RE = re.compile(rf"\bthe\s+{_WHICH}\s+(?:squid\s+)?games\b", re.IGNORECASE)
_OUTCOME_RE = re.compile(r"\b(?:won|wins?|winners?|happen(?:s|ed)?|surviv(?:e|es|ed|ors?)|hosted)\b", re.IGNORECASE)
_MIN_OPTIONS = 2


def _points_at_unnamed_event(question: str) -> bool:
    """Return True when the wording points at an event without naming it.

    Args:
        question: User question.

    Returns:
        Whether a phrase such as "the first one" stands in for an event.
    """
    if _ONE_RE.search(question) and not _ANTECEDENT_RE.search(question):
        return True
    if _EVENT_RE.search(question):
        return True
    return bool(_GAMES_RE.search(question) and _OUTCOME_RE.search(question))


def clarifying_question(question: str, catalog: SeasonCatalog) -> str | None:
    """Return the reply for an ambiguous question, or ``None`` to answer it.

    Args:
        question: User question.
        catalog: Seasons configured for the wiki.

    Returns:
        A question listing the seasons.  Wikis with fewer than two seasons,
        and questions about a spin-off, keep the general message for the
        year phrases that already triggered it.
    """
    if named_editions(question) or named_years(question) or named_seasons(question, latest=0):
        return None
    unnamed_year = is_ambiguous_edition_question(question)
    options = [catalog.seasons[number].option for number in sorted(catalog.seasons)]
    if len(options) < _MIN_OPTIONS or catalog.names_spin_off(question):
        return AMBIGUOUS_EDITION_ANSWER if unnamed_year else None
    if not unnamed_year and not _points_at_unnamed_event(question):
        return None
    listed = "\n".join(f"- {option}" for option in options)
    return f'Which one do you mean?\n\n{listed}\n\nPlease ask again with the season, for example "season 1".'
