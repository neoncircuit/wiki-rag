"""Offline tests for the newcomer question set and its scoring."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from click.testing import CliRunner

from src.evaluation import newcomer_cli
from src.evaluation.newcomer_analyzer import analyze_newcomers, cited_titles, contains_phrase, score_result
from src.evaluation.newcomer_dataset import NewcomerDataset, NewcomerSample
from src.utils.paths import config_path

BUNDLED = config_path("eval", "squid_game_newcomer.jsonl")


def _row(**overrides: object) -> dict:
    """Return a minimal valid newcomer row.

    Args:
        **overrides: Fields to replace.

    Returns:
        Row dict.
    """
    row = {
        "id": "s1_winner",
        "wiki_id": "squid-game",
        "split": "tune",
        "category": "season",
        "question": "Who won season 1?",
        "expected_behavior": "answer",
        "expected_sources": ["33rd Squid Game", "Seong Gi-hun"],
        "must_include": ["Gi-hun"],
        "must_not_include": ["Mai"],
        "avoid_sources": ["The Challenge"],
    }
    row.update(overrides)
    return row


def _result(answer: str, *titles: str, **extra: object) -> dict:
    """Mimic ``RAGPipeline.query`` output.

    Args:
        answer: Generated answer.
        *titles: Source page titles in order.
        **extra: Additional result fields.

    Returns:
        Pipeline result dict.
    """
    return {"answer": answer, "sources": [{"page_title": title} for title in titles], **extra}


class TestNewcomerDataset:
    def test_bundled_set_size_split_and_wiki(self) -> None:
        dataset = NewcomerDataset(BUNDLED)
        tune = dataset.for_wiki("squid-game", "tune")
        holdout = dataset.for_wiki("squid-game", "holdout")
        assert len(dataset) >= 25
        assert len(tune) + len(holdout) == len(dataset)
        assert 0.3 <= len(holdout) / len(dataset) <= 0.4

    def test_bundled_splits_cover_the_same_risks(self) -> None:
        dataset = NewcomerDataset(BUNDLED)
        for split in ("tune", "holdout"):
            categories = {sample.category for sample in dataset.for_wiki("squid-game", split)}
            assert {"season", "spin_off", "ambiguous", "series"} <= categories

    def test_holdout_does_not_repeat_other_questions(self) -> None:
        dataset = NewcomerDataset(BUNDLED)
        paired = config_path("eval", "squid_game_paired.jsonl").read_text(encoding="utf-8").splitlines()
        seen = {json.loads(line)["vague_question"].lower() for line in paired if line.strip()}
        seen |= {sample.question.lower() for sample in dataset.for_wiki("squid-game", "tune")}
        assert not seen & {sample.question.lower() for sample in dataset.for_wiki("squid-game", "holdout")}

    @pytest.mark.parametrize(
        ("overrides", "message"),
        [
            ({"split": "test"}, "Invalid split"),
            ({"expected_behavior": "refuse"}, "Invalid expected_behavior"),
            ({"expected_sources": []}, "expected_sources"),
            ({"must_include": []}, "must_include"),
            ({"typo": 1}, "unknown"),
        ],
    )
    def test_rejects_invalid_rows(self, tmp_path: Path, overrides: dict, message: str) -> None:
        path = tmp_path / "bad.jsonl"
        path.write_text(json.dumps(_row(**overrides)), encoding="utf-8")
        with pytest.raises(ValueError, match=message):
            NewcomerDataset(path)

    def test_rejects_duplicate_ids(self, tmp_path: Path) -> None:
        path = tmp_path / "dup.jsonl"
        path.write_text("\n".join([json.dumps(_row())] * 2), encoding="utf-8")
        with pytest.raises(ValueError, match="duplicate id"):
            NewcomerDataset(path)


class TestScoring:
    def test_phrases_match_whole_words_and_ignore_hyphens(self) -> None:
        assert contains_phrase("Seong Gi hun won.", "Gi-hun")
        assert contains_phrase("It has seven episodes.", "7|seven")
        assert not contains_phrase("The main winner", "Mai")

    def test_reads_single_and_grouped_citations(self) -> None:
        sources = _result("", "A", "B", "C")["sources"]
        assert cited_titles("Fact [Sources: 1, 2]", sources) == ["A", "B"]
        assert cited_titles("Fact [Source 2]. More [Sources 1, 3] [Source 9].", sources) == ["B", "A", "C"]

    def test_correct_answer_passes(self) -> None:
        scores = score_result(NewcomerSample(**_row()), _result("Gi-hun won [Source 2].", "Other", "33rd Squid Game"))
        assert scores == {"answer_pass": 1.0, "avoided_source_cited": 0.0, "source_hit": 1.0, "mrr": 0.5}

    def test_spin_off_answer_fails(self) -> None:
        result = _result("The winner is Mai [Source 1].", "Season 1 (The Challenge)", "33rd Squid Game")
        scores = score_result(NewcomerSample(**_row()), result)
        assert scores["answer_pass"] == 0.0
        assert scores["avoided_source_cited"] == 1.0
        assert scores["source_hit"] == 1.0

    def test_clarify_needs_flag_and_options(self) -> None:
        sample = NewcomerSample(
            **_row(expected_behavior="clarify", expected_sources=[], must_include=["season 1"], must_not_include=[])
        )
        text = "Do you mean season 1 or season 3?"
        assert score_result(sample, _result(text, needs_clarification=True)) == {
            "answer_pass": 1.0,
            "avoided_source_cited": 0.0,
        }
        assert score_result(sample, _result(text))["answer_pass"] == 0.0
        assert score_result(sample, _result("Which one?", needs_clarification=True))["answer_pass"] == 0.0

    def test_needless_clarification_fails(self) -> None:
        result = _result("Do you mean Gi-hun?", "33rd Squid Game", needs_clarification=True)
        assert score_result(NewcomerSample(**_row()), result)["answer_pass"] == 0.0


class TestAnalyzer:
    def test_averages_repeats_and_separates_splits(self) -> None:
        samples = [NewcomerSample(**_row()), NewcomerSample(**_row(id="other", split="holdout"))]
        good = _result("Gi-hun won.", "33rd Squid Game")
        bad = _result("Unknown.", "Elsewhere")
        query_fn = MagicMock(side_effect=[good, bad, bad, bad])
        report = analyze_newcomers(samples, "squid-game", query_fn, "fake", "hybrid", repeats=2)
        assert report.scores_by_difficulty["tune"]["answer_pass"] == 0.5
        assert report.scores_by_difficulty["holdout_season"]["answer_pass"] == 0.0
        assert all(call.args[0] == "squid-game" for call in query_fn.call_args_list)

    def test_rejects_empty_samples(self) -> None:
        with pytest.raises(ValueError, match="No newcomer questions"):
            analyze_newcomers([], "squid-game", MagicMock(), "fake", "hybrid")


class TestCommand:
    def test_runs_tune_only_by_default_and_logs_to_mlflow(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        dataset = tmp_path / "set.jsonl"
        rows = [_row(), _row(id="hidden", split="holdout", question="Who won it all?")]
        dataset.write_text("\n".join(json.dumps(row) for row in rows), encoding="utf-8")
        pipeline = MagicMock()
        pipeline.query.return_value = _result("Gi-hun won [Source 1].", "33rd Squid Game")
        tracker = MagicMock()
        tracker.return_value.log_run.return_value = "run-1"
        monkeypatch.setattr(newcomer_cli, "WikiRegistry", MagicMock())
        monkeypatch.setattr(newcomer_cli, "VectorStore", MagicMock())
        monkeypatch.setattr(newcomer_cli, "_create_llm", MagicMock())
        monkeypatch.setattr(newcomer_cli, "_ensure_hybrid_index", MagicMock(return_value="hybrid"))
        monkeypatch.setattr(newcomer_cli, "RAGPipeline", MagicMock(return_value=pipeline))
        monkeypatch.setattr(newcomer_cli, "MLFlowTracker", tracker)
        output = tmp_path / "out.json"

        result = CliRunner().invoke(
            newcomer_cli.analyze_newcomers_cmd,
            ["squid-game", "--dataset", str(dataset), "--output", str(output)],
        )

        assert result.exit_code == 0, result.output
        assert [call.args[1] for call in pipeline.query.call_args_list] == ["Who won season 1?"]
        assert "MLFlow run: run-1" in result.output
        assert tracker.return_value.log_run.call_args.kwargs["extra_params"]["split"] == "tune"
        assert json.loads(output.read_text(encoding="utf-8"))["num_samples"] == 1
