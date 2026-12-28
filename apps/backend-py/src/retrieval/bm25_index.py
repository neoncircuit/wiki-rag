"""BM25 sparse retrieval index.

Builds a per-wiki keyword index from ingested chunks at ingestion
time and persists it to disk.  Provides fast exact-match and
term-frequency-based search that complements semantic vector
retrieval.
"""

import json
import re
from pathlib import Path
from typing import Any

from rank_bm25 import BM25Okapi

from src.utils.logger import get_logger
from src.utils.paths import data_path, resolve_repo_path

logger = get_logger(__name__)

_DEFAULT_DATA_DIR = data_path("bm25")

_WORD_RE = re.compile(r"[a-z0-9]+")


def _tokenize(text: str) -> list[str]:
    """Tokenize text into lowercase alphanumeric words.

    Strips punctuation so that ``"game?"`` matches ``"game"``.

    Args:
        text: Raw text to tokenize.

    Returns:
        List of lowercase word tokens.
    """
    return _WORD_RE.findall(text.lower())


class BM25Index:
    """Per-wiki BM25 index for sparse keyword retrieval.

    Builds an in-memory ``BM25Okapi`` index from a list of chunk
    dicts (the same format produced by the ingestor).  The index is
    persisted to ``data/bm25/{wiki_id}_bm25.json`` so that it can be
    loaded at query time without re-ingesting.

    Args:
        data_dir: Directory for persisted index files.
    """

    def __init__(self, data_dir: Path | None = None) -> None:
        self._data_dir = resolve_repo_path(data_dir) if data_dir else _DEFAULT_DATA_DIR
        self._indices: dict[str, BM25Okapi] = {}
        self._documents: dict[str, list[dict[str, Any]]] = {}

    def build(self, wiki_id: str, chunks: list[dict[str, Any]]) -> None:
        """Build and persist a BM25 index for a wiki.

        Args:
            wiki_id: The wiki slug.
            chunks: List of chunk dicts with ``text`` and ``metadata``
                (must contain ``page_title`` and ``chunk_index``).
        """
        if not chunks:
            logger.warning("No chunks to index for wiki '%s'", wiki_id)
            return

        corpus = [_tokenize(chunk["text"]) for chunk in chunks]
        index = BM25Okapi(corpus)

        self._indices[wiki_id] = index
        self._documents[wiki_id] = chunks

        self._data_dir.mkdir(parents=True, exist_ok=True)
        path = self._data_dir / f"{wiki_id}_bm25.json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(chunks, f, ensure_ascii=False)

        logger.info(
            "Built BM25 index for '%s': %d chunks, saved to %s",
            wiki_id,
            len(chunks),
            path,
        )

    def load(self, wiki_id: str) -> bool:
        """Load a persisted BM25 index for a wiki.

        Args:
            wiki_id: The wiki slug.

        Returns:
            ``True`` if the index was loaded successfully,
            ``False`` if no persisted index exists.
        """
        if wiki_id in self._indices:
            return True

        path = self._data_dir / f"{wiki_id}_bm25.json"
        if not path.exists():
            logger.debug("No persisted BM25 index for '%s'", wiki_id)
            return False

        with open(path, encoding="utf-8") as f:
            chunks = json.load(f)

        if not chunks:
            logger.warning("Persisted BM25 index for '%s' is empty", wiki_id)
            return False

        corpus = [_tokenize(chunk["text"]) for chunk in chunks]
        self._indices[wiki_id] = BM25Okapi(corpus)
        self._documents[wiki_id] = chunks

        logger.info("Loaded BM25 index for '%s': %d chunks", wiki_id, len(chunks))
        return True

    def search(
        self,
        wiki_id: str,
        query: str,
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        """Search a wiki's BM25 index for chunks matching the query.

        If the index is not already loaded, attempts to load it from
        disk.  Returns an empty list if the wiki has no index.

        Args:
            wiki_id: The wiki slug to search.
            query: Natural language query string.
            top_k: Number of results to return.

        Returns:
            A list of result dicts sorted by BM25 score (descending),
            each containing ``text``, ``metadata``, and ``score``.
            Hits that share no query tokens are omitted.
        """
        if not self.load(wiki_id):
            logger.warning("No BM25 index available for wiki '%s'", wiki_id)
            return []

        index = self._indices[wiki_id]
        docs = self._documents[wiki_id]

        tokenized_query = _tokenize(query)
        if not tokenized_query:
            return []

        query_tokens = set(tokenized_query)
        scores = index.get_scores(tokenized_query)

        ranked_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
        results: list[dict[str, Any]] = []

        for idx in ranked_indices:
            chunk = docs[idx]
            doc_tokens = set(_tokenize(chunk["text"]))
            if not (query_tokens & doc_tokens):
                continue
            results.append(
                {
                    "text": chunk["text"],
                    "metadata": chunk.get("metadata", {}),
                    "score": float(scores[idx]),
                }
            )
            if len(results) >= top_k:
                break

        logger.info(
            "BM25 search for '%s' on '%s': %d results",
            query[:50],
            wiki_id,
            len(results),
        )
        return results

    def delete(self, wiki_id: str) -> bool:
        """Delete a wiki's BM25 index from memory and disk.

        Args:
            wiki_id: The wiki slug to delete.

        Returns:
            ``True`` if the index existed and was deleted,
            ``False`` otherwise.
        """
        existed = wiki_id in self._indices
        self._indices.pop(wiki_id, None)
        self._documents.pop(wiki_id, None)

        path = self._data_dir / f"{wiki_id}_bm25.json"
        if path.exists():
            path.unlink()

        if existed:
            logger.info("Deleted BM25 index for '%s'", wiki_id)
        return existed
