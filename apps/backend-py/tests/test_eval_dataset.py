"""Tests for evaluation dataset loading and validation."""

import json
from pathlib import Path

import pytest

from src.evaluation.dataset import EvalDataset, EvalSample
from src.utils.paths import data_path


@pytest.fixture
def sample_jsonl(tmp_path: Path) -> Path:
    """Write a minimal valid JSONL dataset and return its path."""
    data = [
        {
            "id": "test_001",
            "question": "Who is Player 456?",
            "expected_answer": "Seong Gi Hun",
            "key_facts": ["Player 456 is Seong Gi Hun"],
            "entity_pairs": {"Player 456": "Seong Gi Hun"},
            "expected_sources": ["Seong Gi Hun"],
            "difficulty": "simple",
            "category": "character",
        },
        {
            "id": "test_002",
            "question": "What is the prize money?",
            "expected_answer": "45.6 billion won",
            "key_facts": ["Prize is 45.6 billion won"],
            "entity_pairs": {"prize": "45.6 billion won"},
            "expected_sources": ["Squid Game (season 1)"],
            "difficulty": "simple",
            "category": "plot",
        },
        {
            "id": "test_003",
            "question": "Compare Red Light Green Light and Glass Bridge.",
            "expected_answer": "Different games with different mechanics.",
            "key_facts": ["First is RLGL", "Fifth is Glass Bridge"],
            "entity_pairs": {},
            "expected_sources": ["Red Light, Green Light", "Glass Bridge"],
            "difficulty": "complex",
            "category": "game_mechanics",
        },
    ]
    path = tmp_path / "test_eval.jsonl"
    path.write_text("\n".join(json.dumps(d) for d in data), encoding="utf-8")
    return path


class TestEvalSample:
    def test_auto_generates_id_from_question(self) -> None:
        sample = EvalSample(
            question="Who is Player 456?",
            expected_answer="Seong Gi Hun",
            key_facts=["Player 456 is Seong Gi Hun"],
            entity_pairs={"Player 456": "Seong Gi Hun"},
            expected_sources=["Seong Gi Hun"],
            difficulty="simple",
            category="character",
        )
        assert len(sample.id) == 12

    def test_preserves_explicit_id(self) -> None:
        sample = EvalSample(
            id="custom_id",
            question="Who is Player 456?",
            expected_answer="Seong Gi Hun",
            key_facts=[],
            entity_pairs={},
            expected_sources=[],
            difficulty="simple",
            category="character",
        )
        assert sample.id == "custom_id"

    def test_rejects_invalid_difficulty(self) -> None:
        with pytest.raises(ValueError, match="Invalid difficulty"):
            EvalSample(
                question="Q",
                expected_answer="A",
                key_facts=[],
                entity_pairs={},
                expected_sources=[],
                difficulty="impossible",
                category="test",
            )

    def test_rejects_empty_question(self) -> None:
        with pytest.raises(ValueError, match="Question must not be empty"):
            EvalSample(
                question="  ",
                expected_answer="A",
                key_facts=[],
                entity_pairs={},
                expected_sources=[],
                difficulty="simple",
                category="test",
            )

    def test_rejects_empty_expected_answer(self) -> None:
        with pytest.raises(ValueError, match="Expected answer must not be empty"):
            EvalSample(
                question="Q",
                expected_answer="  ",
                key_facts=[],
                entity_pairs={},
                expected_sources=[],
                difficulty="simple",
                category="test",
            )


class TestEvalDataset:
    def test_loads_valid_jsonl(self, sample_jsonl: Path) -> None:
        dataset = EvalDataset(sample_jsonl)
        assert len(dataset) == 3

    def test_iterates_samples(self, sample_jsonl: Path) -> None:
        dataset = EvalDataset(sample_jsonl)
        questions = [s.question for s in dataset]
        assert "Who is Player 456?" in questions

    def test_get_by_id(self, sample_jsonl: Path) -> None:
        dataset = EvalDataset(sample_jsonl)
        sample = dataset.get_by_id("test_002")
        assert sample is not None
        assert sample.question == "What is the prize money?"

    def test_get_by_id_returns_none_for_missing(self, sample_jsonl: Path) -> None:
        dataset = EvalDataset(sample_jsonl)
        assert dataset.get_by_id("nonexistent") is None

    def test_filter_by_difficulty(self, sample_jsonl: Path) -> None:
        dataset = EvalDataset(sample_jsonl)
        simple = dataset.filter_by_difficulty("simple")
        assert len(simple) == 2
        assert all(s.difficulty == "simple" for s in simple)

    def test_filter_by_category(self, sample_jsonl: Path) -> None:
        dataset = EvalDataset(sample_jsonl)
        characters = dataset.filter_by_category("character")
        assert len(characters) == 1

    def test_content_hash_is_consistent(self, sample_jsonl: Path) -> None:
        d1 = EvalDataset(sample_jsonl)
        d2 = EvalDataset(sample_jsonl)
        assert d1.content_hash == d2.content_hash

    def test_raises_for_missing_file(self, tmp_path: Path) -> None:
        with pytest.raises(FileNotFoundError, match="Eval dataset not found"):
            EvalDataset(tmp_path / "nonexistent.jsonl")

    def test_raises_for_invalid_json(self, tmp_path: Path) -> None:
        path = tmp_path / "bad.jsonl"
        path.write_text("not valid json", encoding="utf-8")
        with pytest.raises(ValueError, match="invalid JSON"):
            EvalDataset(path)

    def test_raises_for_missing_fields(self, tmp_path: Path) -> None:
        path = tmp_path / "missing.jsonl"
        path.write_text(json.dumps({"question": "Q"}), encoding="utf-8")
        with pytest.raises(ValueError, match="missing fields"):
            EvalDataset(path)

    def test_skips_blank_lines(self, tmp_path: Path) -> None:
        path = tmp_path / "blanks.jsonl"
        obj = {
            "question": "Q",
            "expected_answer": "A",
            "key_facts": [],
            "entity_pairs": {},
            "expected_sources": [],
            "difficulty": "simple",
            "category": "test",
        }
        content = "\n\n" + json.dumps(obj) + "\n\n"
        path.write_text(content, encoding="utf-8")
        dataset = EvalDataset(path)
        assert len(dataset) == 1

    def test_loads_squid_game_eval_dataset(self) -> None:
        path = data_path("eval", "squid_game_eval.jsonl")
        if not path.exists():
            pytest.skip("squid_game_eval.jsonl not available")
        dataset = EvalDataset(path)
        assert len(dataset) >= 20
        difficulties = {s.difficulty for s in dataset}
        assert "simple" in difficulties
        assert "medium" in difficulties
        assert "complex" in difficulties
