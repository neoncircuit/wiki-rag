"""Click command for newcomer question evaluation."""

from __future__ import annotations

import sys
from typing import Any

import click

from src.evaluation.cli import _create_llm, _ensure_hybrid_index, _load_wiki_config
from src.evaluation.mlflow_tracker import MLFlowTracker
from src.evaluation.newcomer_analyzer import analyze_newcomers
from src.evaluation.newcomer_dataset import NewcomerDataset, resolve_newcomer_dataset_path
from src.evaluation.pipeline_evaluator import EvaluationReport, PipelineEvaluator
from src.indexing.vector_store import VectorStore
from src.pipeline.rag_pipeline import RAGPipeline
from src.registry.registry import WikiRegistry
from src.utils.logger import get_logger
from src.utils.paths import data_path

logger = get_logger(__name__)


def _print_report(report: EvaluationReport) -> None:
    """Print group scores and per-question results for the tune split.

    Holdout questions are only summarised, so they do not guide tuning.

    Args:
        report: Newcomer evaluation report.
    """
    click.echo(click.style("Newcomer Question Evaluation", bold=True))
    click.echo(f"  Model: {report.model}   Questions: {report.num_samples}")
    for group, scores in report.scores_by_difficulty.items():
        click.echo(f"  [{group}] " + "  ".join(f"{name}={value:.3f}" for name, value in scores.items()))
    for row in report.per_query_results:
        if row["split"] == "tune":
            scores = "  ".join(f"{name}={value:.2f}" for name, value in row["scores"].items())
            click.echo(f"    {row['id']}: {scores}")


@click.command("analyze-newcomers")
@click.argument("wiki_id")
@click.option("--dataset", type=click.Path(), default=None, help="Path to newcomer JSONL dataset.")
@click.option(
    "--split",
    type=click.Choice(["tune", "holdout", "all"], case_sensitive=False),
    default="tune",
    help="Questions to run (default: tune). Use holdout only to measure finished work.",
)
@click.option("--provider", type=click.Choice(["ollama", "claude"], case_sensitive=False), default=None)
@click.option("--model", default=None, help="Override the configured chat model.")
@click.option("--top-k", type=click.IntRange(min=1), default=5, help="Number of chunks to retrieve (default: 5).")
@click.option("--repeats", type=click.IntRange(min=1), default=1, help="Runs per question (default: 1).")
@click.option("--output", type=click.Path(), default=None, help="Write results JSON to this path.")
@click.option("--no-mlflow", is_flag=True, default=False, help="Disable MLFlow logging.")
def analyze_newcomers_cmd(
    wiki_id: str,
    dataset: str | None,
    split: str,
    provider: str | None,
    model: str | None,
    top_k: int,
    repeats: int,
    output: str | None,
    no_mlflow: bool,
) -> None:
    """Score questions from users with no knowledge of the show."""
    if not WikiRegistry().get_wiki(wiki_id):
        click.echo(f"Error: Wiki '{wiki_id}' is not registered.", err=True)
        sys.exit(1)
    try:
        questions = NewcomerDataset(dataset or resolve_newcomer_dataset_path(wiki_id))
    except (FileNotFoundError, ValueError) as exc:
        click.echo(f"Error: {exc}", err=True)
        sys.exit(1)
    samples = questions.for_wiki(wiki_id, None if split == "all" else split)
    if not samples:
        click.echo(f"Error: No '{split}' questions for wiki_id '{wiki_id}'.", err=True)
        sys.exit(1)

    config = _load_wiki_config(wiki_id)
    if model:
        config = {**config, "llm": {**config.get("llm", {}), "model": model}}
    vector_store = VectorStore()
    retrieval_mode = _ensure_hybrid_index(wiki_id, vector_store, config, "naive")
    pipeline = RAGPipeline(
        llm=_create_llm(provider, config),
        vector_store=vector_store,
        default_top_k=top_k,
        retrieval_mode=retrieval_mode,
        config=config,
    )

    def query_fn(wid: str, question: str, k: int) -> dict[str, Any]:
        return pipeline.query(wid, question, top_k=k)

    report = analyze_newcomers(
        samples=samples,
        wiki_id=wiki_id,
        query_fn=query_fn,
        model=str(config.get("llm", {}).get("model", "unknown")),
        pipeline_mode=retrieval_mode,
        top_k=top_k,
        repeats=repeats,
    )
    _print_report(report)
    output_path = output or str(data_path("eval", "results", f"newcomer_{report.run_id}.json"))
    PipelineEvaluator.save_results(report, output_path)
    click.echo(f"\nResults saved to: {output_path}")

    if not no_mlflow:
        eval_config = config.get("evaluation", {})
        tracker = MLFlowTracker(
            experiment_name=eval_config.get("mlflow_experiment", "wiki-rag-evaluation"),
            tracking_uri=eval_config.get("mlflow_tracking_uri"),
        )
        run_id = tracker.log_run(
            report,
            extra_params={
                "analysis": "newcomer",
                "split": split,
                "repeats": repeats,
                "top_k": top_k,
                "dataset_hash": questions.content_hash[:12],
            },
        )
        if run_id:
            click.echo(f"MLFlow run: {run_id}")


def register_newcomer_command(cli: click.Group) -> None:
    """Register the newcomer evaluation command on the root Click group.

    Args:
        cli: Root CLI group from ``main.py``.
    """
    cli.add_command(analyze_newcomers_cmd)
