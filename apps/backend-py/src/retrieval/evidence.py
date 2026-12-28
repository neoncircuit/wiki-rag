"""Heuristics for underspecified queries and weak retrieval evidence.

These checks stay lexical and deterministic so unit tests can cover
them without a live LLM.  They decide when to rewrite a query and
when retrieved chunks are too weak to treat as an answer.
"""

from __future__ import annotations

import re
from typing import Any

from src.retrieval.lexical_expand import lexical_retrieval_terms

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_WORD_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9'-]*")
_HYPHENATED_NAME_RE = re.compile(r"\b[A-Za-z]+-[A-Za-z]+\b")

_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "the",
        "is",
        "are",
        "was",
        "were",
        "be",
        "been",
        "being",
        "of",
        "to",
        "in",
        "on",
        "for",
        "and",
        "or",
        "but",
        "with",
        "at",
        "by",
        "from",
        "as",
        "that",
        "this",
        "these",
        "those",
        "it",
        "its",
        "who",
        "what",
        "when",
        "where",
        "why",
        "how",
        "which",
        "do",
        "does",
        "did",
        "can",
        "could",
        "should",
        "would",
        "about",
        "into",
        "than",
        "then",
        "them",
        "they",
        "their",
        "there",
        "here",
        "please",
        "tell",
        "me",
        "my",
        "your",
    }
)

_PRONOUNS = frozenset(
    {
        "he",
        "she",
        "they",
        "it",
        "this",
        "that",
        "him",
        "her",
        "them",
        "those",
        "these",
        "his",
        "hers",
        "their",
    }
)

_VAGUE_PREFIXES = (
    "what happened",
    "who won",
    "how does it",
    "how did it",
    "tell me about",
    "what about",
    "and then",
    "what happened to",
)

INSUFFICIENT_EVIDENCE_ANSWER = (
    "The retrieved wiki context is insufficient to answer this question. "
    "No relevant passages were found, so the system will not guess."
)

WEAK_EVIDENCE_NOTE = (
    "Evidence quality: WEAK. The retrieved passages may be only loosely related "
    "to the question. Answer only facts that are explicitly supported by the "
    "context. If the context does not answer the question, say that the wiki "
    "context is insufficient. Do not invent names, events, numbers, or plot details."
)

PARTIAL_EVIDENCE_NOTE = (
    "Evidence quality: PARTIAL OR COMPLETE. Use only the provided context. "
    "State the asked fact in the first sentence. Do not hedge if the context "
    "contains the answer. If some parts of the question are unsupported, answer "
    "the supported parts and list the missing details explicitly."
)


def tokenize(text: str) -> list[str]:
    """Split text into lowercase alphanumeric tokens.

    Args:
        text: Raw input text.

    Returns:
        List of tokens.
    """
    return _TOKEN_RE.findall(text.lower())


def content_tokens(text: str) -> set[str]:
    """Return content tokens with stopwords removed.

    Args:
        text: Raw input text.

    Returns:
        Set of content tokens.
    """
    return {token for token in tokenize(text) if token not in _STOPWORDS and len(token) > 1}


def has_named_entity(query: str) -> bool:
    """Return True when a question already names a wiki-searchable entity.

    Hyphenated names and capitalised tokens after the first word count as
    named entities. Sentence-initial question words do not.

    Args:
        query: User question.

    Returns:
        Whether the query already contains a specific name or title.
    """
    stripped = query.strip()
    if not stripped:
        return False
    if _HYPHENATED_NAME_RE.search(stripped):
        return True

    words = _WORD_RE.findall(stripped)
    for index, word in enumerate(words):
        if index == 0:
            continue
        if word[0].isupper() and word.lower() not in _STOPWORDS:
            return True
    return False


def is_underspecified(query: str) -> bool:
    """Return True when a query is too vague for exact wiki lookup.

    Questions that already name an entity stay specific, even when short.
    Remaining short questions, pronoun-heavy follow-ups, and vague prefixes
    are treated as underspecified so retrieval can rewrite them.

    Args:
        query: User question.

    Returns:
        Whether the query should be rewritten before retrieval.
    """
    stripped = query.strip()
    if not stripped:
        return True
    if has_named_entity(stripped):
        return False

    words = tokenize(stripped)
    if len(words) <= 8:
        return True
    if any(word in _PRONOUNS for word in words):
        return True

    lowered = stripped.lower()
    return any(lowered.startswith(prefix) for prefix in _VAGUE_PREFIXES)


def _chunk_text(chunk: dict[str, Any]) -> str:
    """Join chunk body and page title for overlap checks.

    Args:
        chunk: Retrieval result dict.

    Returns:
        Combined text used for lexical overlap.
    """
    metadata = chunk.get("metadata") or {}
    title = str(metadata.get("page_title", ""))
    body = str(chunk.get("text", ""))
    return f"{title} {body}"


def retrieval_is_weak(query: str, chunks: list[dict[str, Any]]) -> bool:
    """Return True when retrieved chunks are empty or lexically unrelated.

    A result set is weak when there are no chunks, when every BM25
    score is zero, or when no content token from the query or its
    lexical expansions appears in any chunk title or body.

    Args:
        query: Original user question.
        chunks: Retrieved chunk dicts.

    Returns:
        Whether the evidence should be treated as weak.
    """
    if not chunks:
        return True

    query_tokens = content_tokens(query)
    for term in lexical_retrieval_terms(query):
        query_tokens |= content_tokens(term)
    if not query_tokens:
        return False

    return all(not (query_tokens & content_tokens(_chunk_text(chunk))) for chunk in chunks)
