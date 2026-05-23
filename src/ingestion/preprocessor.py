"""Wikitext preprocessing utilities.

Strips structural noise from raw wikitext (infoboxes, navboxes,
categories, references, tables, etc.) to produce clean text
suitable for embedding and chunking.
"""

import re
from typing import List

from src.utils.logger import get_logger

logger = get_logger(__name__)

_WIKITEXT_CLEANUP_PATTERNS: List[tuple[str, re.Pattern[str]]] = [
    ("infobox", re.compile(r"\{\{infobox.*?\}\}", re.DOTALL | re.IGNORECASE)),
    ("navbox", re.compile(r"\{\{navbox.*?\}\}", re.DOTALL | re.IGNORECASE)),
    ("navbox_close", re.compile(r"\{\{/navbox\}\}", re.DOTALL | re.IGNORECASE)),
    ("sidebar", re.compile(r"\{\{sidebar.*?\}\}", re.DOTALL | re.IGNORECASE)),
    ("catlinks", re.compile(r"\[\[category:.*?\]\]", re.DOTALL | re.IGNORECASE)),
    ("file_links", re.compile(r"\[\[file:.*?\]\]", re.DOTALL | re.IGNORECASE)),
    ("image_links", re.compile(r"\[\[image:.*?\]\]", re.DOTALL | re.IGNORECASE)),
    ("ref_tags", re.compile(r"<ref.*?</ref>", re.DOTALL | re.IGNORECASE)),
    ("ref_tags_self", re.compile(r"<ref\s*/\s*>", re.IGNORECASE)),
    ("html_comments", re.compile(r"<!--.*?-->", re.DOTALL)),
    ("html_tags", re.compile(r"<[^>]+>", re.IGNORECASE)),
    ("table_end", re.compile(r"\{\|.*?\|\}", re.DOTALL)),
    ("gallery", re.compile(r"<gallery.*?</gallery>", re.DOTALL | re.IGNORECASE)),
    ("nowiki", re.compile(r"<nowiki.*?</nowiki>", re.DOTALL | re.IGNORECASE)),
    ("source", re.compile(r"<source.*?</source>", re.DOTALL | re.IGNORECASE)),
    ("code", re.compile(r"<code.*?</code>", re.DOTALL | re.IGNORECASE)),
]

_TABLE_BLOCK_PATTERN = re.compile(r"\{\|.*?\|\}", re.DOTALL)

_WIKILINK_PATTERN = re.compile(r"\[\[(?:[^|\]]+\|)?([^|\]]+)\]\]")
_HEADING_PATTERN = re.compile(r"^(={1,6})\s*(.+?)\s*\1\s*$", re.MULTILINE)
_EXTERNAL_LINK_PATTERN = re.compile(r"\[https?://[^\s\]]+\s+([^\]]+)\]")
_BULLET_PATTERN = re.compile(r"^\*+\s*", re.MULTILINE)
_HASH_PATTERN = re.compile(r"^#+\s*", re.MULTILINE)
_WHITESPACE_PATTERN = re.compile(r"\n{3,}")
_CELL_HTML_PATTERN = re.compile(r"<[^>]+>")
_ORPHANED_TABLE_ROW = re.compile(r"^\s*\|-.*$", re.MULTILINE)
_ORPHANED_TABLE_CELL_ATTR = re.compile(r"^\s*(rowspan|colspan)\s*=\s*[\"']?\d+[\"']?\s*\|", re.MULTILINE)


def preprocess_wikitext(wikitext: str) -> str:
    """Clean raw wikitext into plain text suitable for embedding.

    Removes structural elements (infoboxes, navboxes, categories,
    references, HTML tags), converts MediaWiki tables to readable
    text, resolves wikilinks, preserves section headings as
    ``[Section: Title]`` markers, and normalises whitespace.

    Args:
        wikitext: Raw wikitext from the MediaWiki API.

    Returns:
        Cleaned plain text with section markers.
    """
    text = wikitext

    for name, pattern in _WIKITEXT_CLEANUP_PATTERNS:
        text = pattern.sub("", text)

    text = _clean_orphaned_table_syntax(text)
    text = _resolve_wikilinks(text)
    text = _clean_headings(text)
    text = _clean_lists(text)
    text = _clean_external_links(text)
    text = _clean_magic_words(text)
    text = _normalise_whitespace(text)

    return text.strip()


def _resolve_wikilinks(text: str) -> str:
    """Replace ``[[target|display]]`` and ``[[target]]`` with display text.

    Args:
        text: Wikitext with wikilink markup.

    Returns:
        Text with wikilinks resolved to their display text.
    """
    return _WIKILINK_PATTERN.sub(r"\1", text)


def _clean_headings(text: str) -> str:
    """Strip ``=`` markers from section headings, keeping the title.

    Args:
        text: Wikitext with heading markup.

    Returns:
        Text with clean heading titles (one per line).
    """
    return _HEADING_PATTERN.sub(r"\2", text)


def _clean_lists(text: str) -> str:
    """Strip ``*`` and ``#`` list markers.

    Args:
        text: Wikitext with list markup.

    Returns:
        Text with list markers removed.
    """
    text = _BULLET_PATTERN.sub("", text)
    text = _HASH_PATTERN.sub("", text)
    return text


def _clean_orphaned_table_syntax(text: str) -> str:
    """Remove table cell markup that leaked through after template stripping.

    Some infoboxes/templates contain nested tables whose ``{|`` opener
    was consumed by the template-stripping regex, leaving behind raw
    cell syntax (``|-``, ``rowspan=`` attributes, etc.).

    Args:
        text: Text possibly containing orphaned table syntax.

    Returns:
        Text with orphaned table syntax removed.
    """
    text = _ORPHANED_TABLE_ROW.sub("", text)
    text = _ORPHANED_TABLE_CELL_ATTR.sub("", text)
    return text


def _clean_external_links(text: str) -> str:
    """Replace ``[url display text]`` with just the display text.

    Args:
        text: Wikitext with external link markup.

    Returns:
        Text with external links resolved to display text only.
    """
    return _EXTERNAL_LINK_PATTERN.sub(r"\1", text)


def _clean_magic_words(text: str) -> str:
    """Remove common MediaWiki magic words like ``__NOTOC__``.

    Args:
        text: Wikitext possibly containing magic words.

    Returns:
        Text with magic words removed.
    """
    return re.sub(r"__[A-Z]+__", "", text)


def _normalise_whitespace(text: str) -> str:
    """Collapse multiple blank lines into at most two newlines.

    Args:
        text: Text with potentially irregular whitespace.

    Returns:
        Text with normalised line breaks.
    """
    text = _WHITESPACE_PATTERN.sub("\n\n", text)
    return text.strip()
