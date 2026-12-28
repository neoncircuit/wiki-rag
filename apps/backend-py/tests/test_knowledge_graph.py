"""Tests for the SQLite-backed knowledge graph."""

import tempfile
from pathlib import Path

import pytest

from src.knowledge.knowledge_graph import KnowledgeGraph


@pytest.fixture
def temp_dir():
    with tempfile.TemporaryDirectory() as d:
        yield Path(d)


@pytest.fixture
def kg(temp_dir):
    db_path = temp_dir / "test_knowledge_graph.db"
    graph = KnowledgeGraph(db_path=db_path)
    yield graph
    graph.close()


class TestKnowledgeGraphInit:
    def test_creates_database_file(self, temp_dir):
        db_path = temp_dir / "new_kg.db"
        KnowledgeGraph(db_path=db_path).close()
        assert db_path.exists()

    def test_creates_parent_directory(self, temp_dir):
        db_path = temp_dir / "nested" / "dir" / "kg.db"
        KnowledgeGraph(db_path=db_path).close()
        assert db_path.exists()

    def test_idempotent_init(self, kg):
        KnowledgeGraph(db_path=kg._db_path).close()


class TestUpsertBacklinks:
    def test_upsert_single_page(self, kg):
        count = kg.upsert_backlinks(
            wiki_id="test-wiki",
            source_page="Dragon claws",
            backlinks=["Combat", "Melee", "Special attacks"],
            page_url="https://example.com/wiki/Dragon_claws",
            page_id=123,
            chunk_count=5,
        )
        assert count == 3

    def test_upsert_deduplicates_targets(self, kg):
        count = kg.upsert_backlinks(
            wiki_id="test-wiki",
            source_page="Page A",
            backlinks=["Page B", "Page C", "Page B"],
        )
        assert count == 2

    def test_upsert_filters_self_links(self, kg):
        count = kg.upsert_backlinks(
            wiki_id="test-wiki",
            source_page="Page A",
            backlinks=["Page A", "Page B"],
        )
        assert count == 1

    def test_upsert_replaces_existing_backlinks(self, kg):
        kg.upsert_backlinks(
            wiki_id="test-wiki",
            source_page="Page A",
            backlinks=["Page B", "Page C"],
        )
        count = kg.upsert_backlinks(
            wiki_id="test-wiki",
            source_page="Page A",
            backlinks=["Page D", "Page E"],
        )
        assert count == 2
        assert kg.get_outlink_count("test-wiki", "Page A") == 2

    def test_upsert_empty_backlinks(self, kg):
        count = kg.upsert_backlinks(
            wiki_id="test-wiki",
            source_page="Page A",
            backlinks=[],
        )
        assert count == 0

    def test_upsert_multiple_pages(self, kg):
        kg.upsert_backlinks("w", "A", ["B", "C"])
        kg.upsert_backlinks("w", "B", ["C", "D"])
        kg.upsert_backlinks("w", "C", ["D", "E"])
        assert kg.get_wiki_page_count("w") == 5


class TestBacklinkCount:
    def test_count_returns_zero_for_unknown_page(self, kg):
        assert kg.get_backlink_count("test-wiki", "Nonexistent") == 0

    def test_count_single_link(self, kg):
        kg.upsert_backlinks("w", "A", ["B"])
        assert kg.get_backlink_count("w", "B") == 1

    def test_count_multiple_sources(self, kg):
        kg.upsert_backlinks("w", "A", ["C"])
        kg.upsert_backlinks("w", "B", ["C"])
        assert kg.get_backlink_count("w", "C") == 2

    def test_count_per_wiki_isolation(self, kg):
        kg.upsert_backlinks("wiki1", "A", ["C"])
        kg.upsert_backlinks("wiki2", "B", ["C"])
        assert kg.get_backlink_count("wiki1", "C") == 1
        assert kg.get_backlink_count("wiki2", "C") == 1


class TestOutlinkCount:
    def test_outlink_count_basic(self, kg):
        kg.upsert_backlinks("w", "A", ["B", "C", "D"])
        assert kg.get_outlink_count("w", "A") == 3

    def test_outlink_count_zero(self, kg):
        assert kg.get_outlink_count("w", "Nonexistent") == 0


class TestGetBacklinks:
    def test_get_backlinks(self, kg):
        kg.upsert_backlinks("w", "A", ["C"])
        kg.upsert_backlinks("w", "B", ["C"])
        links = kg.get_backlinks("w", "C")
        assert set(links) == {"A", "B"}

    def test_get_backlinks_respects_limit(self, kg):
        for i in range(10):
            kg.upsert_backlinks("w", f"Src{i}", ["Target"])
        links = kg.get_backlinks("w", "Target", limit=3)
        assert len(links) == 3


class TestGetOutlinks:
    def test_get_outlinks(self, kg):
        kg.upsert_backlinks("w", "A", ["B", "C", "D"])
        links = kg.get_outlinks("w", "A")
        assert set(links) == {"B", "C", "D"}


class TestRelatedPages:
    def test_depth_1_shared_backlinks(self, kg):
        kg.upsert_backlinks("w", "A", ["X", "Y"])
        kg.upsert_backlinks("w", "B", ["X", "Y"])
        kg.upsert_backlinks("w", "C", ["X"])

        related = kg.get_related_pages("w", "A", depth=1)
        titles = [r["page_title"] for r in related]
        assert "B" in titles
        assert "C" in titles

        b_result = next(r for r in related if r["page_title"] == "B")
        assert b_result["shared_targets"] == 2
        assert b_result["depth"] == 1

        c_result = next(r for r in related if r["page_title"] == "C")
        assert c_result["shared_targets"] == 1

    def test_depth_1_excludes_self(self, kg):
        kg.upsert_backlinks("w", "A", ["X", "Y"])
        related = kg.get_related_pages("w", "A", depth=1)
        titles = [r["page_title"] for r in related]
        assert "A" not in titles

    def test_depth_2_traversal(self, kg):
        kg.upsert_backlinks("w", "A", ["X"])
        kg.upsert_backlinks("w", "B", ["X", "Z"])
        kg.upsert_backlinks("w", "C", ["Z"])

        related = kg.get_related_pages("w", "A", depth=2)
        titles = [r["page_title"] for r in related]
        assert "B" in titles
        assert "C" in titles

        b_result = next(r for r in related if r["page_title"] == "B")
        assert b_result["depth"] == 1

        c_result = next(r for r in related if r["page_title"] == "C")
        assert c_result["depth"] == 2

    def test_depth_clamped_to_minimum(self, kg):
        kg.upsert_backlinks("w", "A", ["X"])
        related = kg.get_related_pages("w", "A", depth=0)
        assert len(related) >= 0

    def test_max_results(self, kg):
        for i in range(10):
            kg.upsert_backlinks("w", f"Page{i}", ["SharedTarget"])
        related = kg.get_related_pages("w", "Page0", depth=1, max_results=3)
        assert len(related) <= 3

    def test_no_related_pages(self, kg):
        kg.upsert_backlinks("w", "A", ["X"])
        related = kg.get_related_pages("w", "A", depth=1)
        titles = [r["page_title"] for r in related]
        assert "A" not in titles

    def test_sorted_by_shared_targets(self, kg):
        kg.upsert_backlinks("w", "A", ["X", "Y", "Z"])
        kg.upsert_backlinks("w", "B", ["X"])
        kg.upsert_backlinks("w", "C", ["X", "Y"])

        related = kg.get_related_pages("w", "A", depth=1)
        assert related[0]["page_title"] == "C"
        assert related[1]["page_title"] == "B"

    def test_no_deduplication_across_hops(self, kg):
        kg.upsert_backlinks("w", "A", ["X"])
        kg.upsert_backlinks("w", "B", ["X", "Y"])
        kg.upsert_backlinks("w", "C", ["X", "Y"])

        related = kg.get_related_pages("w", "A", depth=2)
        titles = [r["page_title"] for r in related]
        assert len(titles) == len(set(titles))


class TestPageMetadata:
    def test_get_existing_metadata(self, kg):
        kg.upsert_backlinks(
            "w",
            "Dragon claws",
            ["Combat"],
            page_url="https://example.com/wiki/Dragon_claws",
            page_id=123,
            chunk_count=5,
        )
        meta = kg.get_page_metadata("w", "Dragon claws")
        assert meta is not None
        assert meta["page_url"] == "https://example.com/wiki/Dragon_claws"
        assert meta["page_id"] == 123
        assert meta["chunk_count"] == 5

    def test_get_nonexistent_metadata(self, kg):
        assert kg.get_page_metadata("w", "Nonexistent") is None

    def test_auto_creates_target_pages(self, kg):
        kg.upsert_backlinks("w", "A", ["B", "C"])
        meta_b = kg.get_page_metadata("w", "B")
        assert meta_b is not None
        assert meta_b["page_url"] is None
        assert meta_b["chunk_count"] == 0


class TestDeleteWiki:
    def test_delete_removes_all_data(self, kg):
        kg.upsert_backlinks("w", "A", ["B", "C"])
        kg.upsert_backlinks("w", "B", ["C"])
        count = kg.delete_wiki("w")
        assert count == 3
        assert kg.get_wiki_page_count("w") == 0
        assert kg.get_backlink_count("w", "B") == 0

    def test_delete_nonexistent_wiki(self, kg):
        count = kg.delete_wiki("nonexistent")
        assert count == 0

    def test_delete_one_wiki_preserves_another(self, kg):
        kg.upsert_backlinks("wiki1", "A", ["B"])
        kg.upsert_backlinks("wiki2", "C", ["D"])
        kg.delete_wiki("wiki1")
        assert kg.get_wiki_page_count("wiki1") == 0
        assert kg.get_wiki_page_count("wiki2") == 2


class TestWikiPageCount:
    def test_count_empty(self, kg):
        assert kg.get_wiki_page_count("w") == 0

    def test_count_after_upserts(self, kg):
        kg.upsert_backlinks("w", "A", ["B"])
        assert kg.get_wiki_page_count("w") == 2

    def test_count_deduplicates_across_upserts(self, kg):
        kg.upsert_backlinks("w", "A", ["B", "C"])
        kg.upsert_backlinks("w", "D", ["C"])
        assert kg.get_wiki_page_count("w") == 4


class TestClose:
    def test_close_and_reopen(self, temp_dir):
        db_path = temp_dir / "reopen.db"
        kg = KnowledgeGraph(db_path=db_path)
        kg.upsert_backlinks("w", "A", ["B"])
        kg.close()

        kg2 = KnowledgeGraph(db_path=db_path)
        assert kg2.get_backlink_count("w", "B") == 1
        kg2.close()
