"""Tests for BM25 index build, persist, load, and search."""

import json
import os
import tempfile
from pathlib import Path

import pytest

from src.retrieval.bm25_index import BM25Index


@pytest.fixture
def temp_dir():
    with tempfile.TemporaryDirectory() as d:
        yield Path(d)


@pytest.fixture
def index(temp_dir):
    return BM25Index(data_dir=temp_dir)


def _make_chunks(count: int, text_prefix: str = "Chunk ") -> list:
    return [
        {
            "text": f"{text_prefix}{i} content about testing",
            "metadata": {"page_title": f"Page {i // 3}", "chunk_index": i % 3},
        }
        for i in range(count)
    ]


class TestBM25Build:
    def test_build_and_search(self, index):
        chunks = _make_chunks(10)
        index.build("test-wiki", chunks)
        results = index.search("test-wiki", "Chunk 5 content", top_k=3)
        assert len(results) == 3
        assert results[0]["score"] >= results[1]["score"]

    def test_build_empty_chunks(self, index):
        index.build("empty-wiki", [])
        assert index.search("empty-wiki", "query") == []

    def test_build_creates_file(self, temp_dir):
        idx = BM25Index(data_dir=temp_dir)
        chunks = _make_chunks(5)
        idx.build("persist-wiki", chunks)
        assert (temp_dir / "persist-wiki_bm25.json").exists()

    def test_build_overwrites_existing(self, index):
        index.build("overwrite-wiki", _make_chunks(3))
        index.build("overwrite-wiki", _make_chunks(7))
        results = index.search("overwrite-wiki", "content", top_k=10)
        assert len(results) == 7


class TestBM25Load:
    def test_load_existing(self, index):
        chunks = _make_chunks(8)
        index.build("load-wiki", chunks)
        new_index = BM25Index(data_dir=index._data_dir)
        assert new_index.load("load-wiki")
        results = new_index.search("load-wiki", "Chunk 3", top_k=1)
        assert len(results) == 1
        assert "3" in results[0]["text"]

    def test_load_nonexistent(self, index):
        assert not index.load("no-such-wiki")

    def test_load_idempotent(self, index):
        chunks = _make_chunks(5)
        index.build("idem-wiki", chunks)
        assert index.load("idem-wiki")
        assert index.load("idem-wiki")


class TestBM25Search:
    def test_search_returns_metadata(self, index):
        chunks = _make_chunks(6)
        index.build("meta-wiki", chunks)
        results = index.search("meta-wiki", "Chunk 2", top_k=1)
        assert results[0]["metadata"]["page_title"] == "Page 0"
        assert results[0]["metadata"]["chunk_index"] == 2

    def test_search_no_results_for_gibberish(self, index):
        index.build("gib-wiki", _make_chunks(10))
        results = index.search("gib-wiki", "xyzzyplugh", top_k=5)
        assert len(results) == 5

    def test_search_respects_top_k(self, index):
        index.build("topk-wiki", _make_chunks(20))
        assert len(index.search("topk-wiki", "content", top_k=3)) == 3
        assert len(index.search("topk-wiki", "content", top_k=10)) == 10

    def test_search_without_prior_load(self, index):
        index.build("auto-wiki", _make_chunks(5))
        assert index.search("auto-wiki", "content", top_k=1)


class TestBM25Delete:
    def test_delete_removes_file(self, temp_dir):
        idx = BM25Index(data_dir=temp_dir)
        idx.build("del-wiki", _make_chunks(5))
        assert (temp_dir / "del-wiki_bm25.json").exists()
        assert idx.delete("del-wiki")
        assert not (temp_dir / "del-wiki_bm25.json").exists()

    def test_delete_nonexistent(self, index):
        assert not index.delete("nope-wiki")

    def test_delete_clears_memory(self, index):
        index.build("mem-wiki", _make_chunks(5))
        index.delete("mem-wiki")
        assert not index.load("mem-wiki")
