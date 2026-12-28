"""Tests for pipeline evaluation orchestrator."""

import json
from pathlib import Path
from unittest.mock import MagicMock

from src.evaluation.dataset import EvalDataset, EvalSample
from src.evaluation.judge import JudgeResult
from src.evaluation.pipeline_evaluator import EvaluationReport, PipelineEvaluator


def _make_sample(**overrides) -> EvalSample:
    """Create a minimal eval sample with optional overrides."""
    defaults = {
        "id": "test_001",
        "question": "Who is Player 456?",
        "expected_answer": "Seong Gi Hun",
        "key_facts": ["Player 456 is Seong Gi Hun"],
        "entity_pairs": {"Player 456": "Seong Gi Hun"},
        "expected_sources": ["Seong Gi Hun"],
        "difficulty": "simple",
        "category": "character",
    }
    defaults.update(overrides)
    return EvalSample(**defaults)


def _make_pipeline_result(answer: str, page_titles: list[str]) -> dict:
    """Create a pipeline result dict mimicking RAGPipeline.query() output."""
    return {
        "answer": answer,
        "sources": [
            {
                "page_title": title,
                "page_url": f"https://wiki/{title}",
                "distance": 0.5,
                "score": 0.8,
                "chunk_preview": f"Content about {title}...",
            }
            for title in page_titles
        ],
    }


class TestPipelineEvaluator:
    def test_evaluate_with_mocked_pipeline(self) -> None:
        mock_judge = MagicMock()
        mock_judge.score.return_value = JudgeResult(score=8, reasoning="Good")

        mock_pipeline = MagicMock()
        mock_pipeline.return_value = _make_pipeline_result(
            "Player 456 is Seong Gi Hun.",
            ["Seong Gi Hun"],
        )

        sample = _make_sample()
        dataset = EvalDataset.__new__(EvalDataset)
        dataset.samples = [sample]
        dataset.content_hash = "abc123"
        dataset.path = Path("test.jsonl")

        from src.evaluation.generation_evaluator import GenerationEvaluator
        from src.evaluation.retrieval_evaluator import RetrievalEvaluator

        evaluator = PipelineEvaluator(
            retrieval_evaluator=RetrievalEvaluator(),
            generation_evaluator=GenerationEvaluator(judge=mock_judge),
        )

        report = evaluator.evaluate(
            dataset=dataset,
            wiki_id="squid-game",
            pipeline_query_fn=mock_pipeline,
            pipeline_mode="naive",
            model="mistral",
            judge_model="mistral",
        )

        assert isinstance(report, EvaluationReport)
        assert report.wiki_id == "squid-game"
        assert report.num_samples == 1
        assert len(report.per_query_results) == 1

    def test_handles_pipeline_failure_gracefully(self) -> None:
        mock_pipeline = MagicMock(side_effect=RuntimeError("Ollama not running"))

        sample = _make_sample()
        dataset = EvalDataset.__new__(EvalDataset)
        dataset.samples = [sample]
        dataset.content_hash = "abc123"
        dataset.path = Path("test.jsonl")

        evaluator = PipelineEvaluator()
        report = evaluator.evaluate(
            dataset=dataset,
            wiki_id="squid-game",
            pipeline_query_fn=mock_pipeline,
        )

        assert len(report.per_query_results) == 1
        assert "error" in report.per_query_results[0]
        assert report.mean_scores.get("source_recall", 0) == 0.0

    def test_aggregates_multiple_samples(self) -> None:
        mock_pipeline = MagicMock()
        mock_pipeline.return_value = _make_pipeline_result(
            "Answer",
            ["Seong Gi Hun"],
        )

        samples = [
            _make_sample(id="s1", difficulty="simple"),
            _make_sample(id="s2", difficulty="medium", expected_sources=["Other"]),
        ]
        dataset = EvalDataset.__new__(EvalDataset)
        dataset.samples = samples
        dataset.content_hash = "abc123"
        dataset.path = Path("test.jsonl")

        evaluator = PipelineEvaluator()
        report = evaluator.evaluate(
            dataset=dataset,
            wiki_id="squid-game",
            pipeline_query_fn=mock_pipeline,
        )

        assert report.num_samples == 2
        assert "simple" in report.scores_by_difficulty

    def test_retrieval_only_mode(self) -> None:
        mock_pipeline = MagicMock()
        mock_pipeline.return_value = _make_pipeline_result(
            "Player 456 is Seong Gi Hun.",
            ["Seong Gi Hun"],
        )

        sample = _make_sample()
        dataset = EvalDataset.__new__(EvalDataset)
        dataset.samples = [sample]
        dataset.content_hash = "abc123"
        dataset.path = Path("test.jsonl")

        evaluator = PipelineEvaluator(generation_evaluator=None)
        report = evaluator.evaluate(
            dataset=dataset,
            wiki_id="squid-game",
            pipeline_query_fn=mock_pipeline,
        )

        query_result = report.per_query_results[0]
        assert query_result["retrieval"]["source_recall"] == 1.0
        assert query_result["generation"] == {}

    def test_save_results(self, tmp_path: Path) -> None:
        report = EvaluationReport(
            run_id="20260523_120000",
            wiki_id="squid-game",
            pipeline_mode="naive",
            model="mistral",
            judge_model="mistral",
            num_samples=1,
            mean_scores={"source_recall": 1.0},
            scores_by_difficulty={"simple": {"source_recall": 1.0}},
            per_query_results=[],
            timestamp="2026-05-23T12:00:00+00:00",
        )

        output = tmp_path / "results.json"
        PipelineEvaluator.save_results(report, output)

        assert output.exists()
        data = json.loads(output.read_text(encoding="utf-8"))
        assert data["run_id"] == "20260523_120000"
        assert data["mean_scores"]["source_recall"] == 1.0

    def test_perfect_retrieval_metrics(self) -> None:
        mock_pipeline = MagicMock()
        mock_pipeline.return_value = _make_pipeline_result(
            "Answer",
            ["Seong Gi Hun", "Squid Game"],
        )

        sample = _make_sample(expected_sources=["Seong Gi Hun", "Squid Game"])
        dataset = EvalDataset.__new__(EvalDataset)
        dataset.samples = [sample]
        dataset.content_hash = "abc123"
        dataset.path = Path("test.jsonl")

        evaluator = PipelineEvaluator()
        report = evaluator.evaluate(
            dataset=dataset,
            wiki_id="squid-game",
            pipeline_query_fn=mock_pipeline,
        )

        result = report.per_query_results[0]
        assert result["retrieval"]["source_recall"] == 1.0
        assert result["retrieval"]["source_precision"] == 1.0
