"""Tests for Reciprocal Rank Fusion merger."""

import pytest

from src.retrieval.rrf_merger import reciprocal_rank_fusion, _make_doc_id


class TestMakeDocId:
    def test_standard_chunk(self):
        result = {"metadata": {"page_title": "Foo Bar", "chunk_index": 3}}
        assert _make_doc_id(result) == "Foo Bar::3"

    def test_missing_metadata(self):
        result = {"metadata": {}}
        assert _make_doc_id(result) == "::"

    def test_no_metadata_key(self):
        result = {}
        assert _make_doc_id(result) == "::"


class TestRRF:
    def test_single_list_passthrough(self):
        results = [
            {"text": "a", "metadata": {"page_title": "P", "chunk_index": 0}, "distance": 0.1},
            {"text": "b", "metadata": {"page_title": "P", "chunk_index": 1}, "distance": 0.5},
        ]
        merged = reciprocal_rank_fusion([results])
        assert len(merged) == 2
        assert merged[0]["rrf_score"] > merged[1]["rrf_score"]
        assert "a" in merged[0]["text"]

    def test_two_lists_merges(self):
        vector = [
            {"text": "v1", "metadata": {"page_title": "P", "chunk_index": 0}, "distance": 0.1},
            {"text": "v2", "metadata": {"page_title": "P", "chunk_index": 1}, "distance": 0.3},
            {"text": "v3", "metadata": {"page_title": "P", "chunk_index": 2}, "distance": 0.5},
        ]
        bm25 = [
            {"text": "b1", "metadata": {"page_title": "P", "chunk_index": 3}, "score": 5.0},
            {"text": "b2", "metadata": {"page_title": "P", "chunk_index": 4}, "score": 3.0},
        ]
        merged = reciprocal_rank_fusion([vector, bm25])
        assert len(merged) == 5
        assert all("rrf_score" in m for m in merged)

    def test_deduplication(self):
        list_a = [
            {"text": "same", "metadata": {"page_title": "X", "chunk_index": 0}},
        ]
        list_b = [
            {"text": "same", "metadata": {"page_title": "X", "chunk_index": 0}},
        ]
        merged = reciprocal_rank_fusion([list_a, list_b])
        assert len(merged) == 1
        assert merged[0]["rrf_score"] > 0

    def test_empty_lists(self):
        assert reciprocal_rank_fusion([]) == []
        assert reciprocal_rank_fusion([[]]) == []

    def test_k_parameter(self):
        results = [
            {"text": "a", "metadata": {"page_title": "P", "chunk_index": 0}},
            {"text": "b", "metadata": {"page_title": "P", "chunk_index": 1}},
        ]
        merged_k60 = reciprocal_rank_fusion([results], k=60)
        merged_k1 = reciprocal_rank_fusion([results], k=1)
        assert merged_k1[0]["rrf_score"] > merged_k60[0]["rrf_score"]

    def test_weights(self):
        results = [
            {"text": "a", "metadata": {"page_title": "P", "chunk_index": 0}},
            {"text": "b", "metadata": {"page_title": "P", "chunk_index": 1}},
        ]
        merged = reciprocal_rank_fusion([results, results], weights=[2.0, 0.5])
        assert len(merged) == 2

    def test_weight_count_mismatch(self):
        results = [
            {"text": "a", "metadata": {"page_title": "P", "chunk_index": 0}},
        ]
        merged = reciprocal_rank_fusion([results, results], weights=[1.0])
        assert len(merged) == 1

    def test_sorted_descending(self):
        results = [
            {"text": "a", "metadata": {"page_title": "P", "chunk_index": 0}},
            {"text": "b", "metadata": {"page_title": "P", "chunk_index": 1}},
            {"text": "c", "metadata": {"page_title": "P", "chunk_index": 2}},
        ]
        merged = reciprocal_rank_fusion([results])
        scores = [m["rrf_score"] for m in merged]
        assert scores == sorted(scores, reverse=True)
