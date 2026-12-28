"""SQLite-backed knowledge graph for wiki page relationships.

Stores backlinks between pages, page metadata, and supports
graph traversal for multi-hop related page discovery.
"""

import sqlite3
from pathlib import Path
from typing import Any

from src.utils.logger import get_logger
from src.utils.paths import data_path, resolve_repo_path

logger = get_logger(__name__)

_DEFAULT_DB_PATH = data_path("knowledge_graph.db")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS page_metadata (
    wiki_id       TEXT    NOT NULL,
    page_title    TEXT    NOT NULL,
    page_url      TEXT,
    page_id       INTEGER,
    chunk_count   INTEGER DEFAULT 0,
    summary       TEXT,
    PRIMARY KEY (wiki_id, page_title)
);

CREATE TABLE IF NOT EXISTS backlinks (
    wiki_id          TEXT    NOT NULL,
    source_page      TEXT    NOT NULL,
    target_page      TEXT    NOT NULL,
    link_count       INTEGER DEFAULT 1,
    PRIMARY KEY (wiki_id, source_page, target_page),
    FOREIGN KEY (wiki_id, source_page) REFERENCES page_metadata(wiki_id, page_title)
              ON DELETE CASCADE,
    FOREIGN KEY (wiki_id, target_page) REFERENCES page_metadata(wiki_id, page_title)
              ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_backlinks_target
    ON backlinks (wiki_id, target_page);

CREATE INDEX IF NOT EXISTS idx_backlinks_source
    ON backlinks (wiki_id, source_page);

CREATE TABLE IF NOT EXISTS concept_mentions (
    wiki_id          TEXT    NOT NULL,
    page_title       TEXT    NOT NULL,
    concept          TEXT    NOT NULL,
    mention_count    INTEGER DEFAULT 1,
    PRIMARY KEY (wiki_id, page_title, concept),
    FOREIGN KEY (wiki_id, page_title) REFERENCES page_metadata(wiki_id, page_title)
              ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_concept_mentions_concept
    ON concept_mentions (wiki_id, concept);
"""


class KnowledgeGraph:
    """SQLite-backed knowledge graph for wiki page relationships.

    Stores backlinks between wiki pages, page metadata, and concept
    mentions.  Supports graph traversal to discover related pages
    via shared backlinks or multi-hop connections.

    Args:
        db_path: Path to the SQLite database file.  Defaults to
            ``data/knowledge_graph.db``.  The parent directory is
            created automatically if it does not exist.
    """

    def __init__(self, db_path: Path | None = None) -> None:
        self._db_path = resolve_repo_path(db_path) if db_path else _DEFAULT_DB_PATH
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn: sqlite3.Connection | None = None
        self._connect()
        self._init_schema()
        logger.info("KnowledgeGraph initialised at %s", self._db_path)

    def _connect(self) -> None:
        """Open a database connection with foreign key support.

        Raises:
            sqlite3.Error: If the connection cannot be established.
        """
        self._conn = sqlite3.connect(
            str(self._db_path),
            check_same_thread=False,
        )
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA foreign_keys=ON")

    def _init_schema(self) -> None:
        """Create tables and indexes if they do not exist."""
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    def close(self) -> None:
        """Close the database connection."""
        if self._conn:
            self._conn.close()
            self._conn = None
            logger.info("KnowledgeGraph connection closed")

    def upsert_backlinks(
        self,
        wiki_id: str,
        source_page: str,
        backlinks: list[str],
        page_url: str | None = None,
        page_id: int | None = None,
        chunk_count: int = 0,
    ) -> int:
        """Insert or update backlinks for a page.

        Creates or updates the source page's metadata entry and
        upserts each backlink relationship.  Existing backlinks that
        are not in the new list are removed (full replacement).

        Args:
            wiki_id: The wiki slug.
            source_page: Title of the page whose backlinks are being stored.
            backlinks: List of page titles linked from the source page.
            page_url: Optional URL of the source page.
            page_id: Optional MediaWiki page ID.
            chunk_count: Number of chunks produced from this page.

        Returns:
            The number of backlink relationships upserted.
        """
        if not self._conn:
            raise RuntimeError("KnowledgeGraph connection is closed")

        cur = self._conn.cursor()

        cur.execute(
            """INSERT INTO page_metadata (wiki_id, page_title, page_url, page_id, chunk_count)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(wiki_id, page_title) DO UPDATE SET
                   page_url = excluded.page_url,
                   page_id = excluded.page_id,
                   chunk_count = excluded.chunk_count""",
            (wiki_id, source_page, page_url, page_id, chunk_count),
        )

        cur.execute(
            "DELETE FROM backlinks WHERE wiki_id = ? AND source_page = ?",
            (wiki_id, source_page),
        )

        upserted = 0
        seen_targets: set[str] = set()
        for target in backlinks:
            target = target.strip()
            if not target or target.lower() == source_page.lower():
                continue
            if target in seen_targets:
                continue
            seen_targets.add(target)

            cur.execute(
                """INSERT INTO page_metadata (wiki_id, page_title)
                   VALUES (?, ?)
                   ON CONFLICT(wiki_id, page_title) DO NOTHING""",
                (wiki_id, target),
            )

            cur.execute(
                """INSERT INTO backlinks (wiki_id, source_page, target_page, link_count)
                   VALUES (?, ?, ?, 1)
                   ON CONFLICT(wiki_id, source_page, target_page) DO UPDATE SET
                       link_count = link_count + 1""",
                (wiki_id, source_page, target),
            )
            upserted += 1

        self._conn.commit()
        logger.info(
            "Upserted %d backlinks for page '%s' in wiki '%s'",
            upserted,
            source_page[:50],
            wiki_id,
        )
        return upserted

    def get_backlink_count(self, wiki_id: str, page_title: str) -> int:
        """Count how many pages link to a given page.

        Args:
            wiki_id: The wiki slug.
            page_title: Title of the target page.

        Returns:
            The number of distinct source pages linking to the target.
        """
        if not self._conn:
            raise RuntimeError("KnowledgeGraph connection is closed")

        cur = self._conn.cursor()
        cur.execute(
            "SELECT COUNT(*) FROM backlinks WHERE wiki_id = ? AND target_page = ?",
            (wiki_id, page_title),
        )
        row = cur.fetchone()
        count = row[0] if row else 0
        logger.debug(
            "Backlink count for '%s' in wiki '%s': %d",
            page_title[:50],
            wiki_id,
            count,
        )
        return count

    def get_outlink_count(self, wiki_id: str, page_title: str) -> int:
        """Count how many pages a given page links to.

        Args:
            wiki_id: The wiki slug.
            page_title: Title of the source page.

        Returns:
            The number of distinct target pages linked from the source.
        """
        if not self._conn:
            raise RuntimeError("KnowledgeGraph connection is closed")

        cur = self._conn.cursor()
        cur.execute(
            "SELECT COUNT(*) FROM backlinks WHERE wiki_id = ? AND source_page = ?",
            (wiki_id, page_title),
        )
        row = cur.fetchone()
        return row[0] if row else 0

    def get_related_pages(
        self,
        wiki_id: str,
        page_title: str,
        depth: int = 1,
        max_results: int = 50,
    ) -> list[dict[str, Any]]:
        """Discover pages related to a given page via backlink traversal.

        At depth 1, returns all pages that share at least one backlink
        with the given page (pages that both link to the same targets).

        At depth 2, extends the search to pages that share backlinks
        with the depth-1 results, excluding already-visited pages.

        Args:
            wiki_id: The wiki slug.
            page_title: Title of the starting page.
            depth: Number of hops for graph traversal (default: 1).
            max_results: Maximum number of results to return.

        Returns:
            List of dicts with ``page_title``, ``backlink_count``,
            ``shared_targets``, and ``depth`` keys, sorted by number
            of shared backlinks (descending).
        """
        if not self._conn:
            raise RuntimeError("KnowledgeGraph connection is closed")

        if depth < 1:
            depth = 1

        cur = self._conn.cursor()

        visited: set[str] = {page_title.lower()}
        results: list[dict[str, Any]] = []

        current_pages = [page_title]

        for hop in range(1, depth + 1):
            next_pages: list[str] = []

            for src in current_pages:
                cur.execute(
                    """SELECT DISTINCT target_page FROM backlinks
                       WHERE wiki_id = ? AND source_page = ?""",
                    (wiki_id, src),
                )
                targets = {row[0] for row in cur.fetchall()}

                if not targets:
                    continue

                target_list = ",".join(f"'{t.replace(chr(39), chr(39) + chr(39))}'" for t in targets)

                cur.execute(
                    f"""SELECT b.source_page, COUNT(DISTINCT b.target_page) AS shared
                        FROM backlinks b
                        WHERE b.wiki_id = ?
                          AND b.target_page IN ({target_list})
                          AND LOWER(b.source_page) NOT IN ({",".join(f"'{v.replace(chr(39), chr(39) + chr(39))}'" for v in visited)})
                        GROUP BY b.source_page
                        ORDER BY shared DESC
                        LIMIT ?""",
                    (wiki_id, max_results - len(results)),
                )

                for row in cur.fetchall():
                    related_page = row[0]
                    shared_count = row[1]

                    if related_page.lower() in visited:
                        continue

                    visited.add(related_page.lower())
                    next_pages.append(related_page)

                    results.append(
                        {
                            "page_title": related_page,
                            "backlink_count": self.get_backlink_count(wiki_id, related_page),
                            "shared_targets": shared_count,
                            "depth": hop,
                        }
                    )

                    if len(results) >= max_results:
                        break

            current_pages = next_pages
            if not current_pages or len(results) >= max_results:
                break

        results.sort(key=lambda r: r["shared_targets"], reverse=True)
        logger.info(
            "Found %d related pages for '%s' in wiki '%s' (depth=%d)",
            len(results),
            page_title[:50],
            wiki_id,
            depth,
        )
        return results

    def get_page_metadata(
        self,
        wiki_id: str,
        page_title: str,
    ) -> dict[str, Any] | None:
        """Retrieve metadata for a single page.

        Args:
            wiki_id: The wiki slug.
            page_title: Title of the page.

        Returns:
            A dict with ``wiki_id``, ``page_title``, ``page_url``,
            ``page_id``, ``chunk_count``, and ``summary`` keys,
            or ``None`` if the page is not found.
        """
        if not self._conn:
            raise RuntimeError("KnowledgeGraph connection is closed")

        cur = self._conn.cursor()
        cur.execute(
            "SELECT wiki_id, page_title, page_url, page_id, chunk_count, summary "
            "FROM page_metadata WHERE wiki_id = ? AND page_title = ?",
            (wiki_id, page_title),
        )
        row = cur.fetchone()
        if not row:
            return None

        return {
            "wiki_id": row[0],
            "page_title": row[1],
            "page_url": row[2],
            "page_id": row[3],
            "chunk_count": row[4],
            "summary": row[5],
        }

    def get_backlinks(
        self,
        wiki_id: str,
        page_title: str,
        limit: int = 50,
    ) -> list[str]:
        """Get all pages that link to a given page.

        Args:
            wiki_id: The wiki slug.
            page_title: Title of the target page.
            limit: Maximum number of results.

        Returns:
            List of source page titles that link to the target.
        """
        if not self._conn:
            raise RuntimeError("KnowledgeGraph connection is closed")

        cur = self._conn.cursor()
        cur.execute(
            """SELECT source_page FROM backlinks
               WHERE wiki_id = ? AND target_page = ?
               ORDER BY link_count DESC
               LIMIT ?""",
            (wiki_id, page_title, limit),
        )
        return [row[0] for row in cur.fetchall()]

    def get_outlinks(
        self,
        wiki_id: str,
        page_title: str,
        limit: int = 50,
    ) -> list[str]:
        """Get all pages that a given page links to.

        Args:
            wiki_id: The wiki slug.
            page_title: Title of the source page.
            limit: Maximum number of results.

        Returns:
            List of target page titles linked from the source.
        """
        if not self._conn:
            raise RuntimeError("KnowledgeGraph connection is closed")

        cur = self._conn.cursor()
        cur.execute(
            """SELECT target_page FROM backlinks
               WHERE wiki_id = ? AND source_page = ?
               ORDER BY link_count DESC
               LIMIT ?""",
            (wiki_id, page_title, limit),
        )
        return [row[0] for row in cur.fetchall()]

    def delete_wiki(self, wiki_id: str) -> int:
        """Delete all data for a wiki from the knowledge graph.

        Removes all backlinks, concept mentions, and page metadata
        for the given wiki.

        Args:
            wiki_id: The wiki slug.

        Returns:
            The number of page metadata rows deleted.
        """
        if not self._conn:
            raise RuntimeError("KnowledgeGraph connection is closed")

        cur = self._conn.cursor()

        cur.execute(
            "SELECT COUNT(*) FROM page_metadata WHERE wiki_id = ?",
            (wiki_id,),
        )
        count = cur.fetchone()[0]

        cur.execute("DELETE FROM backlinks WHERE wiki_id = ?", (wiki_id,))
        cur.execute("DELETE FROM concept_mentions WHERE wiki_id = ?", (wiki_id,))
        cur.execute("DELETE FROM page_metadata WHERE wiki_id = ?", (wiki_id,))

        self._conn.commit()
        logger.info(
            "Deleted all knowledge graph data for wiki '%s' (%d pages)",
            wiki_id,
            count,
        )
        return count

    def get_wiki_page_count(self, wiki_id: str) -> int:
        """Count the number of pages stored for a wiki.

        Args:
            wiki_id: The wiki slug.

        Returns:
            The number of page metadata entries.
        """
        if not self._conn:
            raise RuntimeError("KnowledgeGraph connection is closed")

        cur = self._conn.cursor()
        cur.execute(
            "SELECT COUNT(*) FROM page_metadata WHERE wiki_id = ?",
            (wiki_id,),
        )
        row = cur.fetchone()
        return row[0] if row else 0

    def upsert_concept(
        self,
        wiki_id: str,
        page_title: str,
        concept: str,
    ) -> None:
        """Insert or increment a concept mention for a page.

        Creates a stub page metadata entry if the page does not exist,
        then upserts the concept mention record.

        Args:
            wiki_id: The wiki slug.
            page_title: Title of the page mentioning the concept.
            concept: The concept string to record.
        """
        if not self._conn:
            raise RuntimeError("KnowledgeGraph connection is closed")

        cur = self._conn.cursor()

        cur.execute(
            """INSERT INTO page_metadata (wiki_id, page_title)
               VALUES (?, ?)
               ON CONFLICT(wiki_id, page_title) DO NOTHING""",
            (wiki_id, page_title),
        )

        cur.execute(
            """INSERT INTO concept_mentions (wiki_id, page_title, concept, mention_count)
               VALUES (?, ?, ?, 1)
               ON CONFLICT(wiki_id, page_title, concept) DO UPDATE SET
                   mention_count = mention_count + 1""",
            (wiki_id, page_title, concept),
        )

        self._conn.commit()

    def get_concepts(
        self,
        wiki_id: str,
        page_title: str,
        limit: int = 50,
    ) -> list[str]:
        """Get concepts associated with a page.

        Args:
            wiki_id: The wiki slug.
            page_title: Title of the page.
            limit: Maximum number of concepts to return.

        Returns:
            A list of concept strings sorted by mention count (descending).
        """
        if not self._conn:
            raise RuntimeError("KnowledgeGraph connection is closed")

        cur = self._conn.cursor()
        cur.execute(
            """SELECT concept FROM concept_mentions
               WHERE wiki_id = ? AND page_title = ?
               ORDER BY mention_count DESC
               LIMIT ?""",
            (wiki_id, page_title, limit),
        )
        return [row[0] for row in cur.fetchall()]
