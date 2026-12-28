"""Offline tests for paired specific-vs-vague quality analysis."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from click.testing import CliRunner

from src.evaluation.generation_evaluator import GenerationEvaluator
from src.evaluation.judge import JudgeResult
from src.evaluation.paired_dataset import PairedDataset, PairedEvalSample
from src.evaluation.quality_analyzer import PairedQualityAnalyzer
from src.evaluation.retrieval_evaluator import RetrievalEvaluator
from src.utils.paths import config_path


def _write_paired(path: Path, rows: list[dict]) -> Path:
    """Write paired JSONL rows and return the path."""
    path.write_text("\n".join(json.dumps(row) for row in rows), encoding="utf-8")
    return path


def _pair(**overrides: object) -> dict:
    """Return a minimal valid paired row."""
    row = {
        "id": "pair_001",
        "wiki_id": "squid-game",
        "specific_question": "Who is Seong Gi-hun and what is his player number?",
        "vague_question": "Who is the main guy?",
        "expected_sources": ["Seong Gi-hun"],
        "expected_answer": "Seong Gi-hun is Player 456.",
        "key_facts": ["Seong Gi-hun is Player 456"],
        "entity_pairs": {"Player 456": "Seong Gi-hun"},
        "difficulty": "simple",
        "category": "character",
    }
    row.update(overrides)
    return row


def _pipeline_result(answer: str, titles: list[str]) -> dict:
    """Mimic RAGPipeline.query output."""
    return {
        "answer": answer,
        "sources": [
            {
                "page_title": title,
                "page_url": f"https://wiki/{title}",
                "chunk_preview": f"Content about {title}",
            }
            for title in titles
        ],
    }


class TestPairedDataset:
    def test_loads_valid_pairs(self, tmp_path: Path) -> None:
        path = _write_paired(tmp_path / "paired.jsonl", [_pair(), _pair(id="pair_002")])
        dataset = PairedDataset(path)
        assert len(dataset) == 2
        assert dataset.samples[0].vague_question == "Who is the main guy?"

    def test_filters_by_wiki_id(self, tmp_path: Path) -> None:
        path = _write_paired(
            tmp_path / "paired.jsonl",
            [_pair(), _pair(id="other", wiki_id="runescape")],
        )
        dataset = PairedDataset(path)
        kept = dataset.for_wiki("squid-game")
        assert len(kept) == 1
        assert kept[0].wiki_id == "squid-game"

    def test_rejects_identical_prompts(self) -> None:
        with pytest.raises(ValueError, match="must differ"):
            PairedEvalSample(
                id="x",
                wiki_id="squid-game",
                specific_question="Same?",
                vague_question="Same?",
                expected_sources=["Seong Gi-hun"],
            )

    def test_rejects_missing_fields(self, tmp_path: Path) -> None:
        path = tmp_path / "bad.jsonl"
        path.write_text(json.dumps({"id": "x", "wiki_id": "squid-game"}), encoding="utf-8")
        with pytest.raises(ValueError, match="missing fields"):
            PairedDataset(path)

    def test_bundled_squid_game_pairs_use_verified_titles(self) -> None:
        path = config_path("eval", "squid_game_paired.jsonl")
        dataset = PairedDataset(path)
        assert 8 <= len(dataset) <= 16
        allowed = {
            "Seong Gi-hun",
            "Kang Sae-byeok",
            "Cho Sang-woo",
            "Oh Il-nam",
            "Han Mi-nyeo",
            "Hwang In-ho",
            "Glass Stepping Stones",
            "Red Light, Green Light (game)",
            "Season 1 (Squid Game)",
            "33rd Squid Game",
            "37th Squid Game",
        }
        for sample in dataset:
            assert sample.wiki_id == "squid-game"
            assert set(sample.expected_sources) <= allowed


class TestPairedQualityAnalyzer:
    def test_reports_retrieval_gap_for_vague_prompt(self, tmp_path: Path) -> None:
        dataset = PairedDataset(_write_paired(tmp_path / "paired.jsonl", [_pair()]))

        def query_fn(wiki_id: str, question: str, top_k: int) -> dict:
            assert wiki_id == "squid-game"
            if "player number" in question:
                return _pipeline_result("Seong Gi-hun is Player 456.", ["Seong Gi-hun"])
            return _pipeline_result("Unknown.", ["Unrelated Page"])

        analyzer = PairedQualityAnalyzer(retrieval_evaluator=RetrievalEvaluator())
        report = analyzer.analyze(
            dataset=dataset,
            wiki_id="squid-game",
            pipeline_query_fn=query_fn,
            mode="retrieval",
        )
        pair = report.pairs[0]
        assert pair["specific"]["retrieval"]["source_recall"] == 1.0
        assert pair["vague"]["retrieval"]["source_recall"] == 0.0
        assert pair["gap"]["source_recall"] == 1.0
        assert report.vague_recall_drop_count == 1
        assert pair["specific"]["generation"] == {}

    def test_ignores_pairs_for_other_wikis(self, tmp_path: Path) -> None:
        dataset = PairedDataset(
            _write_paired(
                tmp_path / "paired.jsonl",
                [_pair(), _pair(id="rs", wiki_id="runescape", expected_sources=["Dragon claws"])],
            )
        )
        query_fn = MagicMock(return_value=_pipeline_result("ok", ["Seong Gi-hun"]))
        analyzer = PairedQualityAnalyzer()
        report = analyzer.analyze(dataset, "squid-game", query_fn, mode="retrieval")
        assert report.num_pairs == 1
        assert query_fn.call_count == 2

    def test_generation_mode_uses_fake_judge(self, tmp_path: Path) -> None:
        dataset = PairedDataset(_write_paired(tmp_path / "paired.jsonl", [_pair()]))
        judge = MagicMock()
        judge.score.return_value = JudgeResult(score=7, reasoning="ok")
        query_fn = MagicMock(return_value=_pipeline_result("Seong Gi-hun is Player 456.", ["Seong Gi-hun"]))
        analyzer = PairedQualityAnalyzer(
            generation_evaluator=GenerationEvaluator(judge=judge),
        )
        report = analyzer.analyze(dataset, "squid-game", query_fn, mode="full")
        generation = report.pairs[0]["specific"]["generation"]
        assert generation["faithfulness"] == 7
        assert generation["key_fact_coverage"] == 1.0
        assert "faithfulness" in report.mean_gap

    def test_save_results(self, tmp_path: Path) -> None:
        dataset = PairedDataset(_write_paired(tmp_path / "paired.jsonl", [_pair()]))
        query_fn = MagicMock(return_value=_pipeline_result("answer", ["Seong Gi-hun"]))
        report = PairedQualityAnalyzer().analyze(dataset, "squid-game", query_fn)
        output = tmp_path / "paired.json"
        PairedQualityAnalyzer.save_results(report, output)
        payload = json.loads(output.read_text(encoding="utf-8"))
        assert payload["analysis"] == "paired"
        assert payload["wiki_id"] == "squid-game"
        assert payload["num_pairs"] == 1

    def test_requires_generation_evaluator_for_full_mode(self, tmp_path: Path) -> None:
        dataset = PairedDataset(_write_paired(tmp_path / "paired.jsonl", [_pair()]))
        with pytest.raises(ValueError, match="generation evaluator"):
            PairedQualityAnalyzer().analyze(
                dataset,
                "squid-game",
                MagicMock(),
                mode="full",
            )


def test_analyze_quality_help_is_registered() -> None:
    """The CLI exposes analyze-quality without needing a live wiki."""
    from main import cli

    result = CliRunner().invoke(cli, ["analyze-quality", "--help"])
    assert result.exit_code == 0
    assert "specific and vague" in result.output


def test_bundled_squid_game_pairs_keep_characters_and_add_editions() -> None:
    """The bundled paired file keeps character pairs and adds edition pairs."""
    dataset = PairedDataset(config_path("eval", "squid_game_paired.jsonl"))
    ids = {sample.id for sample in dataset.samples}
    assert "pair_gihun" in ids
    assert "pair_33rd" in ids
    assert {
        "pair_33rd_games",
        "pair_37th_games",
        "pair_33rd_winner",
        "pair_37th_winner",
        "pair_edition_diff",
    } <= ids
    edition_diff = next(sample for sample in dataset.samples if sample.id == "pair_edition_diff")
    assert edition_diff.expected_sources == ["33rd Squid Game", "37th Squid Game"]
    assert all(sample.wiki_id == "squid-game" for sample in dataset.samples)
