"""Click command for paired specific-vs-vague quality analysis."""

from __future__ import annotations

import sys
from typing import Any

import click
import yaml

from src.evaluation.generation_evaluator import GenerationEvaluator
from src.evaluation.judge import LLMJudge
from src.evaluation.paired_dataset import PairedDataset, resolve_paired_dataset_path
from src.evaluation.quality_analyzer import PairedQualityAnalyzer
from src.evaluation.retrieval_evaluator import RetrievalEvaluator
from src.indexing.vector_store import VectorStore
from src.llm.base import BaseLLM, LLMError
from src.pipeline.rag_pipeline import RAGPipeline
from src.registry.registry import WikiRegistry
from src.utils.logger import get_logger
from src.utils.paths import config_path, data_path

logger = get_logger(__name__)


def _load_wiki_config(wiki_id: str) -> dict[str, Any]:
    """Load global model config with per-wiki overrides applied.

    Args:
        wiki_id: Wiki slug used to look up overrides.

    Returns:
        Merged configuration dictionary.
    """
    path = config_path("model_config.yaml")
    try:
        with open(path, encoding="utf-8") as handle:
            config = yaml.safe_load(handle) or {}
    except (FileNotFoundError, yaml.YAMLError):
        config = {}
    overrides = config.get("wikis", {}).get(wiki_id, {})
    if not overrides:
        return config
    return _deep_merge(config, overrides)


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Recursively merge ``override`` onto ``base`` without mutating inputs."""
    result = base.copy()
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def _create_llm(provider: str | None, config: dict[str, Any]) -> BaseLLM:
    """Create an LLM client from config and an optional provider override.

    Args:
        provider: ``ollama``, ``claude``, or ``None`` to use config.
        config: Merged wiki configuration.

    Returns:
        Initialised LLM client.

    Raises:
        click.ClickException: If the provider cannot be initialised.
    """
    llm_config = config.get("llm", {})
    chosen = (provider or llm_config.get("provider", "ollama")).lower()
    if chosen == "ollama":
        from src.llm.ollama_client import OllamaClient

        try:
            return OllamaClient(
                model=llm_config.get("model", "mistral"),
                base_url=llm_config.get("base_url", "http://localhost:11434"),
            )
        except LLMError as exc:
            raise click.ClickException(str(exc)) from exc
    if chosen in ("claude", "anthropic"):
        from src.llm.claude_client import ClaudeClient

        try:
            return ClaudeClient(model=llm_config.get("model", "claude-sonnet-4-20250514"))
        except LLMError as exc:
            raise click.ClickException(str(exc)) from exc
    raise click.ClickException(f"Unknown LLM provider: '{chosen}'. Use 'ollama' or 'claude'.")


def _ensure_hybrid_index(
    wiki_id: str,
    vector_store: VectorStore,
    config: dict[str, Any],
    pipeline_mode: str,
) -> str:
    """Return the retrieval mode and build BM25 when hybrid retrieval is needed."""
    retrieval_mode = str(config.get("retrieval", {}).get("mode", "vector"))
    if pipeline_mode == "hybrid" or retrieval_mode == "hybrid":
        from src.retrieval.bm25_index import BM25Index

        bm25_index = BM25Index()
        if not bm25_index.load(wiki_id):
            chunks = vector_store.get_all_chunks(wiki_id)
            if chunks:
                bm25_index.build(wiki_id, chunks)
            else:
                click.echo(f"Warning: No chunks found for '{wiki_id}'. Hybrid retrieval may not work.", err=True)
        return "hybrid"
    return retrieval_mode


def _print_report(report: Any) -> None:
    """Print a compact summary of paired quality results."""
    click.echo(click.style("Paired Quality Analysis", bold=True))
    click.echo(f"  Wiki: {report.wiki_id}")
    click.echo(f"  Pairs: {report.num_pairs}")
    click.echo(f"  Mode: {report.mode}")
    click.echo(f"  Vague recall drops: {report.vague_recall_drop_count}")
    for label, scores in (
        ("Specific means", report.mean_specific),
        ("Vague means", report.mean_vague),
        ("Gap (specific - vague)", report.mean_gap),
    ):
        click.echo(click.style(f"\n  {label}:", bold=True))
        for metric, value in scores.items():
            click.echo(f"    {metric}: {value:.3f}")


@click.command("analyze-quality")
@click.argument("wiki_id")
@click.option("--dataset", type=click.Path(), default=None, help="Path to paired JSONL dataset.")
@click.option(
    "--mode",
    type=click.Choice(["full", "retrieval", "generation"], case_sensitive=False),
    default="retrieval",
    help="Analysis scope (default: retrieval).",
)
@click.option(
    "--pipeline-mode",
    type=click.Choice(["naive", "hybrid"], case_sensitive=False),
    default="naive",
    help="Pipeline variant to analyse (default: naive).",
)
@click.option("--provider", type=click.Choice(["ollama", "claude"], case_sensitive=False), default=None)
@click.option("--judge-provider", type=click.Choice(["ollama", "claude"], case_sensitive=False), default=None)
@click.option("--top-k", type=int, default=5, help="Number of chunks to retrieve (default: 5).")
@click.option("--output", type=click.Path(), default=None, help="Write results JSON to this path.")
def analyze_quality(
    wiki_id: str,
    dataset: str | None,
    mode: str,
    pipeline_mode: str,
    provider: str | None,
    judge_provider: str | None,
    top_k: int,
    output: str | None,
) -> None:
    """Compare response quality for paired specific and vague prompts."""
    registry = WikiRegistry()
    wiki = registry.get_wiki(wiki_id)
    if not wiki:
        click.echo(f"Error: Wiki '{wiki_id}' is not registered.", err=True)
        sys.exit(1)

    try:
        dataset_path = dataset or str(resolve_paired_dataset_path(wiki_id))
        paired = PairedDataset(dataset_path)
    except (FileNotFoundError, ValueError) as exc:
        click.echo(f"Error: {exc}", err=True)
        sys.exit(1)

    if not paired.for_wiki(wiki_id):
        click.echo(f"Error: Paired dataset has no rows for wiki_id '{wiki_id}'.", err=True)
        sys.exit(1)

    config = _load_wiki_config(wiki_id)
    rag_llm = _create_llm(provider, config)
    judge_llm = None
    generation_evaluator = None
    if mode in ("full", "generation"):
        judge_llm = _create_llm(judge_provider or provider, config)
        generation_evaluator = GenerationEvaluator(judge=LLMJudge(llm=judge_llm))

    vector_store = VectorStore()
    retrieval_mode = _ensure_hybrid_index(wiki_id, vector_store, config, pipeline_mode)
    pipeline = RAGPipeline(
        llm=rag_llm,
        vector_store=vector_store,
        default_top_k=top_k,
        retrieval_mode=retrieval_mode,
        config=config,
    )

    def query_fn(wid: str, question: str, k: int = top_k) -> dict[str, Any]:
        return pipeline.query(wid, question, top_k=k)

    click.echo(
        f"Analysing '{wiki['name']}' ({len(paired.for_wiki(wiki_id))} pairs, mode={mode}, pipeline={pipeline_mode})\n"
    )
    analyzer = PairedQualityAnalyzer(
        retrieval_evaluator=RetrievalEvaluator(),
        generation_evaluator=generation_evaluator,
    )
    report = analyzer.analyze(
        dataset=paired,
        wiki_id=wiki_id,
        pipeline_query_fn=query_fn,
        pipeline_mode=pipeline_mode,
        mode=mode,
        model=rag_llm.__class__.__name__,
        judge_model=judge_llm.__class__.__name__ if judge_llm else "",
        top_k=top_k,
    )
    _print_report(report)
    output_path = output or str(data_path("eval", "results", f"paired_{report.run_id}.json"))
    PairedQualityAnalyzer.save_results(report, output_path)
    click.echo(f"\nResults saved to: {output_path}")
    logger.info("Paired quality analysis complete for wiki '%s'", wiki_id)


def register_quality_commands(cli: click.Group) -> None:
    """Register quality-analysis commands on the root Click group.

    Args:
        cli: Root CLI group from ``main.py``.
    """
    cli.add_command(analyze_quality)
