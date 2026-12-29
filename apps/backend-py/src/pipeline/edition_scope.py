"""Edition-aware retrieval helpers for questions that name a numbered event.

When a question names an ordinal edition, retrieval adds that edition as
a search term taken from the question itself.  When a question refers to
"that year" without naming an edition or calendar year, generation is
skipped and the caller is asked to name the edition.
"""

from __future__ import annotations

import re
from typing import Any

from src.pipeline.season_catalog import named_seasons, season_ordinals

_ORDINAL_RE = re.compile(r"\b(\d+)(st|nd|rd|th)\b", re.IGNORECASE)
_EVENT_ORDINAL_RE = re.compile(
    rf"{_ORDINAL_RE.pattern}\s+(?:squid\s+games?|games|editions?|competitions?|tournaments?|contests?)\b",
    re.IGNORECASE,
)
_YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")
_WORD_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9'-]*")
_AMBIGUOUS_YEAR_PHRASES = (
    "that year",
    "that year's",
    "this year's",
)
_EDITION_TITLE_WORDS = frozenset({"squid", "game", "games"})

AMBIGUOUS_EDITION_ANSWER = (
    "The question refers to a year or edition that is not named. "
    "The wiki context is insufficient to choose among multiple events. "
    "Ask again with the specific edition, year, or event name."
)

EDITION_EVIDENCE_NOTE = (
    "The question names a specific numbered edition. Answer from passages "
    "about that edition. Do not substitute games, winners, or rules from a "
    "different edition. If the question asks which games were played, list "
    "the games stated for the named edition."
)


def named_editions(question: str) -> list[str]:
    """Return ordinal edition tokens named in the question.

    An ordinal that counts seasons, as in "2nd season", is never an edition.
    When a season is named, a one-digit ordinal may count players or rounds,
    so it is used only if some ordinal describes the event itself.

    Args:
        question: User question.

    Returns:
        Unique ordinals such as ``33rd`` and ``37th``, in question order.
    """
    counted = season_ordinals(question)
    names_event = any(match.start() not in counted for match in _EVENT_ORDINAL_RE.finditer(question))
    skip_small = bool(named_seasons(question, latest=1)) and not names_event
    found: list[str] = []
    for match in _ORDINAL_RE.finditer(question):
        if match.start() in counted or (skip_small and len(match.group(1)) == 1):
            continue
        token = f"{match.group(1)}{match.group(2).lower()}"
        if token not in found:
            found.append(token)
    return found


def is_ambiguous_edition_question(question: str) -> bool:
    """Return True when the question points at an unnamed year or edition.

    Args:
        question: User question.

    Returns:
        Whether the question uses an ambiguous year phrase and names
        neither an ordinal edition nor a calendar year.
    """
    lowered = question.lower()
    if not any(phrase in lowered for phrase in _AMBIGUOUS_YEAR_PHRASES):
        return False
    if named_editions(question):
        return False
    return _YEAR_RE.search(question) is None


def question_targets_edition(question: str) -> bool:
    """Return True when the question is about a named edition itself.

    Character questions that merely mention an edition, such as a player
    number in the 33rd Squid Game, stay on the named person.

    Args:
        question: User question.

    Returns:
        Whether edition-page retrieval should be applied.
    """
    if not named_editions(question):
        return False
    return not _has_extra_proper_name(question)


def named_years(question: str) -> list[str]:
    """Return calendar years named in the question.

    Args:
        question: User question.

    Returns:
        Unique four-digit years in question order.
    """
    found: list[str] = []
    for match in _YEAR_RE.finditer(question):
        year = match.group(0)
        if year not in found:
            found.append(year)
    return found


def _has_extra_proper_name(question: str) -> bool:
    """Return True when the question names an entity besides Squid Game.

    Args:
        question: User question.

    Returns:
        Whether a capitalised token other than Squid Game appears.
    """
    words = _WORD_RE.findall(question)
    for index, word in enumerate(words):
        if index == 0:
            continue
        if word[0].isupper() and word.lower() not in _EDITION_TITLE_WORDS:
            return True
    return False


def edition_retrieval_queries(question: str) -> list[str]:
    """Build retrieval queries from editions named in the question.

    The edition number comes from the user question.  This helper does
    not inject a default edition.  Queries are added only when the
    question is about the edition itself.

    Args:
        question: User question.

    Returns:
        Extra retrieval strings for each named edition.
    """
    if not question_targets_edition(question):
        return []
    queries: list[str] = []
    for edition in named_editions(question):
        titled = f"{edition} Squid Game competition"
        if titled not in queries:
            queries.append(titled)
    return queries


def edition_prompt_note(question: str) -> str:
    """Return a generation note when the question names an edition.

    Args:
        question: User question.

    Returns:
        Extra prompt instruction, or an empty string.
    """
    if named_editions(question):
        return EDITION_EVIDENCE_NOTE
    return ""


def _chunk_title(chunk: dict[str, Any]) -> str:
    """Return the page title stored on a retrieval chunk.

    Args:
        chunk: Retrieval result dict.

    Returns:
        Page title, or an empty string.
    """
    metadata = chunk.get("metadata") or {}
    return str(metadata.get("page_title", ""))


def _title_editions(title: str) -> set[str]:
    """Return ordinal tokens found in a page title.

    Args:
        title: Wiki page title.

    Returns:
        Lowercased ordinal tokens present in the title.
    """
    return {f"{match.group(1)}{match.group(2).lower()}" for match in _ORDINAL_RE.finditer(title)}


def prefer_named_edition_chunks(
    question: str,
    chunks: list[dict[str, Any]],
    top_k: int | None,
) -> list[dict[str, Any]]:
    """Reorder chunks so named edition pages rank ahead of other editions.

    Args:
        question: User question.
        chunks: Retrieved chunks for the current wiki_id.
        top_k: Maximum number of chunks to keep.

    Returns:
        Reordered chunks, truncated to ``top_k`` when provided.
    """
    if not question_targets_edition(question) or not chunks:
        if top_k is None:
            return chunks
        return chunks[:top_k]

    editions = named_editions(question)
    named = set(editions)
    exact_titles = {f"{edition} Squid Game".lower() for edition in editions}

    def rank(chunk: dict[str, Any]) -> tuple[int, int]:
        title = _chunk_title(chunk)
        lowered = title.lower()
        title_editions = _title_editions(title)
        metadata = chunk.get("metadata") or {}
        chunk_index = int(metadata.get("chunk_index", 0) or 0)
        if lowered in exact_titles:
            return (0, chunk_index)
        if title_editions - named and "squid game" in lowered:
            return (2, chunk_index)
        return (1, chunk_index)

    ordered = sorted(enumerate(chunks), key=lambda item: (rank(item[1]), item[0]))
    result = [chunk for _, chunk in ordered]
    if top_k is None:
        return result
    return result[:top_k]
