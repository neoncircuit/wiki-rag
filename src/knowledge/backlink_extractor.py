"""Extract wikilinks from MediaWiki wikitext.

Parses [[Target]] and [[Target|Display]] markup to
build a backlink graph for knowledge extraction.
"""

import re
from typing import List, Set, Tuple

from src.utils.logger import get_logger

logger = get_logger(__name__)


def extract_backlinks(wikitext: str, source_page: str) -> List[str]:
    """Extract all wikilinks from wikitext.

    Parses MediaWiki wikilink syntax:
    - [[Target]] - internal link to page "Target"
    - [[Target|Display]] - internal link to page "Target" showing "Display"

    Filters out links to special namespaces (Category:, File:, Image:, etc.)
    and deduplicates results.

    Args:
        wikitext: Raw wikitext content.
        source_page: The title of the page being processed (used for self-link filtering).

    Returns:
        List of unique linked page titles.
    """
    if not wikitext:
        return []

    links = []

    pattern = r"\[\[([^\]]+)\]\]"

    for match in re.finditer(pattern, wikitext):
        link_target = match.group(1)

        link_text = extract_link_target(link_target)

        if link_text and is_valid_link(link_text):
            links.append(link_text)

    unique_links = list(dict.fromkeys(links))

    logger.debug(
        "Extracted %d backlinks from page '%s'",
        len(unique_links),
        source_page[:50],
    )

    return unique_links


def extract_link_target(link_markup: str) -> str:
    """Extract the target page from wikilink markup.

    Handles both formats:
    - [[Target]] -> returns "Target"
    - [[Target|Display Text]] -> returns "Target"

    Args:
        link_markup: The wikilink markup string (e.g., "Target|Display Text").

    Returns:
        The target page title.
    """
    if "|" in link_markup:
        target = link_markup.split("|", 1)[0].strip()
    else:
        target = link_markup

    return target.strip()


def is_valid_link(link: str) -> bool:
    """Check if a link is a valid internal wikilink.

    Filters out:
    - External links (contains ://)
    - Special namespaces (Category:, File:, Image:, Template:, etc.)
    - Empty links

    Args:
        link: The link target to validate.

    Returns:
        True if the link is a valid internal wikilink, False otherwise.
    """
    if not link or not link.strip():
        return False

    link = link.strip()

    if "://" in link:
        return False

    excluded_prefixes = [
        "Category:",
        "Category talk:",
        "File:",
        "Image:",
        "Template:",
        "Help:",
        "MediaWiki:",
        "Module:",
        "User:",
        "User talk:",
        "Wikipedia:",
    ]

    lower_link = link.lower()
    for prefix in excluded_prefixes:
        if lower_link.startswith(prefix.lower()):
            return False

    return True
