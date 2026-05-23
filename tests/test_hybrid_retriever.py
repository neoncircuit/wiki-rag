"""Tests for hybrid retriever combining vector and BM25 search."""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src.retrieval.bm25_index import BM25Index
from src.retrieval.hybrid_retriever import HybridRetriever


def _make_chunks(count: int, text_prefix: str = "Chunk ") -> list:
    return [
        {
            "text": f"{text_prefix}{i} about testing",
            "metadata": {"page_title": f"Page {i // 3}", "chunk_index": i % 3},
        }
        for i in range(count)
    ]


class TestHybridRetriever:
    def test_retrieve_returns_rrf_scores(self):
        temp_dir = Path("/tmp/test_hybrid_retriever")
        temp_dir.mkdir(parents=True, exist_ok=True)

        vector_store = MagicMock()
        vector_store.query.return_value = [
            {"text": "v1", "metadata": {"page_title": "P", "chunk_index": 0}, "distance": 0.1},
            {"text": "v2", "metadata": {"page_title": "P", "chunk_index": 1}, "distance": 0.5},
        ]

        bm25 = BM25Index(data_dir=temp_dir)
        bm25.build("hw-wiki", _make_chunks(10))

        retriever = HybridRetriever(vector_store=vector_store, bm25_index=bm25, fetch_multiplier=2)
        results = retriever.retrieve("hw-wiki", "test query", top_k=3)

        assert len(results) == 3
        assert all("rrf_score" in r for r in results)

    def test_fetch_multiplier(self):
        temp_dir = Path("/tmp/test_hybrid_fetch")
        temp_dir.mkdir(parents=True, exist_ok=True)

        vector_store = MagicMock()
        vector_store.query.return_value = [
            {"text": f"v{i}", "metadata": {"page_title": "P", "chunk_index": i}, "distance": 0.1 * i}
            for i in range(20)
        ]

        bm25 = BM25Index(data_dir=temp_dir)
        bm25.build("fm-wiki", _make_chunks(20))

        retriever = HybridRetriever(vector_store=vector_store, bm25_index=bm25, fetch_multiplier=5)
        results = retriever.retrieve("fm-wiki", "query", top_k=5)

        assert len(results) == 5
        assert vector_store.query.call_count == 1
        _, kwargs = vector_store.query.call_args
        assert kwargs.get("top_k") == 25

    def test_nonexistent_wiki(self):
        temp_dir = Path("/tmp/test_hybrid_missing")
        temp_dir.mkdir(parents=True, exist_ok=True)

        vector_store = MagicMock()
        vector_store.query.return_value = []

        bm25 = BM25Index(data_dir=temp_dir)

        retriever = HybridRetriever(vector_store=vector_store, bm25_index=bm25)
        results = retriever.retrieve("no-wiki", "query", top_k=5)

        assert len(results) == 0

    def test_default_top_k(self):
        temp_dir = Path("/tmp/test_hybrid_topk")
        temp_dir.mkdir(parents=True, exist_ok=True)

        vector_store = MagicMock()
        vector_store.query.return_value = []

        bm25 = BM25Index(data_dir=temp_dir)
        retriever = HybridRetriever(vector_store=vector_store, bm25_index=bm25, default_top_k=10)

        retriever.retrieve("tk-wiki", "query")
        _, kwargs = vector_store.query.call_args
        assert kwargs.get("top_k") == 30
