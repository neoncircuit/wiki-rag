"""Season catalog and season references in questions.

Newcomers say "season 2" where a wiki may say "37th Squid Game".  The
season catalog comes from per-wiki configuration, so this module holds
no facts about any particular show.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

_CARDINALS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9}
_ORDINALS = {
    "first": 1,
    "second": 2,
    "third": 3,
    "fourth": 4,
    "fifth": 5,
    "sixth": 6,
    "seventh": 7,
    "eighth": 8,
    "ninth": 9,
}
_NUMBER = rf"(?:\d{{1,2}}|{'|'.join(_CARDINALS)})"
_AFTER_RE = re.compile(rf"\bseasons?\s+({_NUMBER}(?:\s*(?:,|and|&)\s*{_NUMBER})*)\b", re.IGNORECASE)
# One digit only: a larger ordinal, as in "33rd season", usually means the event.
_ORDINAL = rf"(?:\d(?:st|nd|rd|th)|{'|'.join(_ORDINALS)})"
_AND = r"(?:\s*,)?\s*(?:and|or|&)\s*(?:the\s+)?"
_TITLE = r"(?:\w+\s+)?(?:games?|show|series)"
# "Which came first, the second season or the third season?" names two seasons,
# so before "season" a comma joins ordinals only in a list that ends in "and".
_ORDINAL_LISTS = (
    (rf"{_ORDINAL}(?:{_AND}{_ORDINAL}){{0,8}}", "season"),
    (rf"{_ORDINAL}(?:\s*,\s*{_ORDINAL}){{1,8}}(?:\s*,)?\s*(?:and|&)\s*(?:the\s+)?{_ORDINAL}", "season"),
    (rf"{_ORDINAL}(?:(?:{_AND}|\s*,\s*){_ORDINAL}){{0,8}}", "seasons"),
)
# "2nd Squid Game season" counts a season, but "2nd game season 1" does not.
_SEASON_ORDINAL_RES = tuple(
    re.compile(rf"\b({ordinals})\s+(?:{word}|{_TITLE}\s+{word}\b(?!\s+#?{_NUMBER}\b))\b", re.IGNORECASE)
    for ordinals, word in _ORDINAL_LISTS
)
_SHORT_RE = re.compile(r"\bs(\d{1,2})\b", re.IGNORECASE)
_LAST_RE = re.compile(r"\b(?:last|final|latest|newest)\s+season\b", re.IGNORECASE)


@dataclass(frozen=True)
class Season:
    """One main-series season.

    Attributes:
        number: Season number.
        pages: Page titles that describe the season, most important first.
        note: Plain statement of what the season covers.
        ends_before_winner: Whether the season stops before its competition has a winner.
        label: Short plain description shown when the user must choose a season.
    """

    number: int
    pages: tuple[str, ...]
    note: str = ""
    ends_before_winner: bool = False
    label: str = ""

    @property
    def option(self) -> str:
        """Return the season as a choice for the user.

        Returns:
            Text such as ``Season 1 (33rd Games, 2020)``.
        """
        return f"Season {self.number} ({self.label})" if self.label else f"Season {self.number}"


@dataclass(frozen=True)
class SeasonCatalog:
    """Seasons and spin-offs configured for one wiki.

    Attributes:
        seasons: Main-series seasons by number.
        spin_off_terms: Question phrases that name a spin-off.
        spin_off_titles: Title fragments that identify spin-off pages.
    """

    seasons: dict[int, Season] = field(default_factory=dict)
    spin_off_terms: tuple[str, ...] = ()
    spin_off_titles: tuple[str, ...] = ()

    @classmethod
    def from_config(cls, config: dict[str, Any] | None) -> SeasonCatalog:
        """Build a catalog from merged wiki configuration.

        Args:
            config: Merged configuration, or ``None``.

        Returns:
            Catalog, empty when the wiki has no ``series`` section.
        """
        section = (config or {}).get("series") or {}
        seasons = {
            int(number): Season(
                number=int(number),
                pages=tuple(entry["pages"]),
                note=str(entry.get("note", "")).strip(),
                ends_before_winner=bool(entry.get("ends_before_winner", False)),
                label=str(entry.get("label", "")).strip(),
            )
            for number, entry in (section.get("seasons") or {}).items()
        }
        return cls(
            seasons=seasons,
            spin_off_terms=tuple(section.get("spin_off_terms") or ()),
            spin_off_titles=tuple(section.get("spin_off_titles") or ()),
        )

    def names_spin_off(self, question: str) -> bool:
        """Return True when the question asks about a spin-off.

        Args:
            question: User question.

        Returns:
            Whether a configured spin-off phrase appears.
        """
        return any(re.search(rf"\b{re.escape(term)}\b", question, re.IGNORECASE) for term in self.spin_off_terms)

    def requested(self, question: str) -> list[Season]:
        """Return the main-series seasons a question is about.

        A season that does not exist resolves to the latest season, whose
        page can show that the series has ended.

        Args:
            question: User question.

        Returns:
            Seasons in question order.  Empty when no season is named, the
            wiki has no catalog, or the question names a spin-off.
        """
        if not self.seasons or self.names_spin_off(question):
            return []
        latest = max(self.seasons)
        numbers = [number if number in self.seasons else latest for number in named_seasons(question, latest)]
        return [self.seasons[number] for number in dict.fromkeys(numbers)]


def season_ordinals(question: str) -> dict[int, int]:
    """Return the ordinals that count seasons, as in "2nd and 3rd seasons".

    Args:
        question: User question.

    Returns:
        Season number for the start position of each ordinal.
    """
    found: dict[int, int] = {}
    for pattern in _SEASON_ORDINAL_RES:
        for match in pattern.finditer(question):
            for token in re.finditer(_ORDINAL, match.group(1), re.IGNORECASE):
                value = token.group(0).lower()
                found[match.start(1) + token.start()] = _ORDINALS.get(value) or int(value[:-2])
    return found


def named_seasons(question: str, latest: int) -> list[int]:
    """Return season numbers named in a question.

    Args:
        question: User question.
        latest: Number used for phrases such as "final season".

    Returns:
        Unique season numbers in question order.
    """
    found: list[tuple[int, int]] = []
    for match in _AFTER_RE.finditer(question):
        for token in re.finditer(_NUMBER, match.group(1), re.IGNORECASE):
            value = token.group(0).lower()
            found.append((match.start(1) + token.start(), _CARDINALS.get(value) or int(value)))
    found.extend(season_ordinals(question).items())
    found.extend((match.start(), int(match.group(1))) for match in _SHORT_RE.finditer(question))
    found.extend((match.start(), latest) for match in _LAST_RE.finditer(question))
    return list(dict.fromkeys(number for _, number in sorted(found)))
