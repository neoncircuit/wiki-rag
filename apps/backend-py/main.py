"""CLI entry point for the Multi-Wiki RAG system.

Provides commands for registering wikis, running ingestion, querying
with natural language, and managing the registry.  Defaults to Ollama
for local LLM inference -- use ``--provider claude`` to switch to
Anthropic Claude (requires ``ANTHROPIC_API_KEY``).
"""

import sys
from pathlib import Path

import click
import yaml
from dotenv import load_dotenv

_BACKEND_ROOT = Path(__file__).resolve().parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from src.handlers.error_handler import WikiRagError  # noqa: E402
from src.indexing.vector_store import VectorStore  # noqa: E402
from src.ingestion.ingestor import Ingestor  # noqa: E402
from src.llm.base import BaseLLM, LLMError  # noqa: E402
from src.pipeline.rag_pipeline import RAGPipeline  # noqa: E402
from src.registry.registry import WikiRegistry  # noqa: E402
from src.utils.logger import get_logger, setup_logging  # noqa: E402
from src.utils.paths import config_path, data_path, env_file  # noqa: E402
from src.utils.rate_limiter import RateLimiter  # noqa: E402

load_dotenv(env_file())

setup_logging()
logger = get_logger(__name__)

_MODEL_CONFIG_PATH = config_path("model_config.yaml")


def _load_config() -> dict:
    """Load model configuration from YAML.

    Returns:
        Parsed configuration dictionary.
    """
    try:
        with open(_MODEL_CONFIG_PATH, encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except (FileNotFoundError, yaml.YAMLError):
        return {}


def _deep_merge(base: dict, override: dict) -> dict:
    """Recursively merge *override* into *base* (override wins on conflicts).

    Args:
        base: The base configuration dict.
        override: The override dict to merge on top.

    Returns:
        A new merged dict (does not mutate inputs).
    """
    result = base.copy()
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def _load_wiki_config(wiki_id: str) -> dict:
    """Load global config with per-wiki overrides applied.

    Args:
        wiki_id: The wiki identifier to look up overrides for.

    Returns:
        Merged configuration dict with wiki-specific overrides applied.
    """
    config = _load_config()
    wiki_overrides = config.get("wikis", {}).get(wiki_id, {})
    if wiki_overrides:
        logger.info("Applying per-wiki config overrides for '%s'", wiki_id)
        return _deep_merge(config, wiki_overrides)
    return config


def _resolve_dataset_path(wiki_id: str) -> Path:
    """Resolve the eval dataset path, trying both hyphen and underscore variants.

    Args:
        wiki_id: The wiki identifier (may contain hyphens or underscores).

    Returns:
        Path to the found JSONL file.

    Raises:
        FileNotFoundError: If neither variant exists on disk.
    """
    eval_dir = data_path("eval")
    candidates = [
        eval_dir / f"{wiki_id}_eval.jsonl",
        eval_dir / f"{wiki_id.replace('-', '_')}_eval.jsonl",
        eval_dir / f"{wiki_id.replace('_', '-')}_eval.jsonl",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    raise FileNotFoundError(f"No eval dataset found for '{wiki_id}'. Tried: {[str(c) for c in candidates]}")


def _create_llm(provider: str | None = None) -> BaseLLM:
    """Create an LLM client based on the configured or specified provider.

    Args:
        provider: Explicit provider name (``"ollama"`` or ``"claude"``).
            If ``None``, reads from config or falls back to ``"ollama"``.

    Returns:
        An initialised LLM client instance.

    Raises:
        click.ClickException: If the provider cannot be initialised.
    """
    config = _load_config()
    llm_config = config.get("llm", {})

    provider = provider or llm_config.get("provider", "ollama")
    provider = provider.lower()

    if provider == "ollama":
        from src.llm.ollama_client import OllamaClient

        try:
            return OllamaClient(
                model=llm_config.get("model", "mistral"),
                base_url=llm_config.get("base_url", "http://localhost:11434"),
            )
        except LLMError as exc:
            raise click.ClickException(str(exc)) from exc

    elif provider == "claude" or provider == "anthropic":
        from src.llm.claude_client import ClaudeClient

        try:
            return ClaudeClient(
                model=llm_config.get("model", "claude-sonnet-4-20250514"),
            )
        except LLMError as exc:
            raise click.ClickException(str(exc)) from exc

    else:
        raise click.ClickException(f"Unknown LLM provider: '{provider}'. Use 'ollama' or 'claude'.")


def _load_registry() -> WikiRegistry:
    """Create a WikiRegistry instance.

    Returns:
        A WikiRegistry with the default persistence path.
    """
    return WikiRegistry()


def _load_vector_store() -> VectorStore:
    """Create a VectorStore instance.

    Returns:
        A VectorStore backed by ChromaDB with the configured embedding provider.
    """
    return VectorStore()


def _load_rate_limiter() -> RateLimiter:
    """Create a RateLimiter instance.

    Returns:
        A RateLimiter with default settings.
    """
    return RateLimiter()


def resolve_retrieval_mode(cli_mode: str, config: dict) -> str:
    """Resolve vector vs hybrid retrieval for a CLI query mode.

    ``hybrid`` forces hybrid retrieval.  ``naive`` and the default
    path honor ``retrieval.mode`` from the merged wiki config.

    Args:
        cli_mode: Effective CLI mode (``naive``, ``hybrid``, ...).
        config: Merged global and per-wiki configuration.

    Returns:
        ``"hybrid"`` or ``"vector"``.
    """
    if cli_mode == "hybrid":
        return "hybrid"
    return str(config.get("retrieval", {}).get("mode", "vector"))


def _ensure_bm25_index(wiki_id: str, vector_store: VectorStore) -> None:
    """Load or rebuild the BM25 index required for hybrid retrieval.

    Args:
        wiki_id: Wiki slug whose BM25 file should exist.
        vector_store: Vector store used to rebuild from stored chunks.
    """
    from src.retrieval.bm25_index import BM25Index

    bm25_index = BM25Index()
    if bm25_index.load(wiki_id):
        return

    logger.info("Building BM25 index for '%s' from existing chunks", wiki_id)
    chunks = vector_store.get_all_chunks(wiki_id)
    if chunks:
        bm25_index.build(wiki_id, chunks)
    else:
        logger.warning("No chunks found for '%s'; hybrid retrieval may fall back to vector search", wiki_id)


@click.group()
@click.version_option(version="0.1.0")
def cli() -> None:
    """Multi-Wiki RAG Pipeline -- register, index, and query MediaWiki wikis."""
    pass


@cli.command()
@click.argument("wiki_id")
@click.argument("name")
@click.argument("base_url")
def register(wiki_id: str, name: str, base_url: str) -> None:
    """Register a new wiki."""
    registry = _load_registry()
    try:
        entry = registry.register(wiki_id, name, base_url)
        click.echo(f"Registered wiki: {entry['id']} -- {entry['name']} ({entry['base_url']})")
    except WikiRagError as exc:
        click.echo(f"Error: {exc}", err=True)
        sys.exit(1)


@cli.command(name="list")
def list_wikis() -> None:
    """List all registered wikis."""
    registry = _load_registry()
    wikis = registry.list_wikis()

    if not wikis:
        click.echo("No wikis registered.")
        return

    click.echo(f"{'ID':<20} {'Name':<30} {'Status':<12} {'Last Indexed'}")
    click.echo("-" * 80)

    for wiki in wikis:
        last_indexed = wiki.get("last_indexed") or "never"
        if last_indexed != "never":
            last_indexed = str(last_indexed)[:19]
        click.echo(f"{wiki['id']:<20} {wiki['name']:<30} {wiki['status']:<12} {last_indexed}")


@cli.command()
@click.argument("wiki_id")
@click.option("--with-summaries", is_flag=True, default=False, help="Generate page-level summaries using LLM.")
def index(wiki_id: str, with_summaries: bool) -> None:
    """Ingest and index a registered wiki."""
    registry = _load_registry()
    vector_store = _load_vector_store()
    rate_limiter = _load_rate_limiter()

    wiki = registry.get_wiki(wiki_id)
    if not wiki:
        click.echo(f"Error: Wiki '{wiki_id}' is not registered.", err=True)
        sys.exit(1)

    click.echo(f"Indexing wiki: {wiki['name']} ({wiki_id})...")

    try:
        ingestor = Ingestor(
            registry=registry,
            rate_limiter=rate_limiter,
        )
        result = ingestor.ingest(wiki_id, generate_summaries=with_summaries)

        pages_fetched = result["pages_fetched"]
        chunks_count = len(result["chunks"])
        click.echo(f"Fetched {pages_fetched} pages, produced {chunks_count} chunks.")

        if with_summaries and "summaries" in result:
            from src.knowledge.summary_store import SummaryStore

            summary_store = SummaryStore(vector_store)
            summaries = result["summaries"]
            summary_count = summary_store.upsert_summaries(wiki_id, summaries)
            click.echo(f"Generated and indexed {summary_count} page summaries.")
        else:
            summary_count = 0

        if not result["chunks"]:
            click.echo("No chunks to index.")
            registry.update_status(wiki_id, "error")
            return

        count = vector_store.upsert_chunks(wiki_id, result["chunks"])

        config = _load_wiki_config(wiki_id)
        retrieval_mode = config.get("retrieval", {}).get("mode", "vector")
        if retrieval_mode == "hybrid":
            from src.retrieval.bm25_index import BM25Index

            bm25_index = BM25Index()
            bm25_index.build(wiki_id, result["chunks"])
            click.echo(f"Built BM25 index for '{wiki_id}'.")

        registry.update_status(wiki_id, "indexed")
        click.echo(f"Indexed {count} chunks into vector store for '{wiki_id}'.")
        if summary_count > 0:
            click.echo(f"Summary collection: {wiki_id}_summaries")
    except WikiRagError as exc:
        registry.update_status(wiki_id, "error")
        click.echo(f"Error during indexing: {exc}", err=True)
        sys.exit(1)


@cli.command()
@click.argument("wiki_id")
@click.argument("question")
@click.option("--top-k", default=5, help="Number of chunks to retrieve.")
@click.option(
    "--provider",
    type=click.Choice(["ollama", "claude"], case_sensitive=False),
    default=None,
    help="LLM provider (default: from config, falls back to ollama).",
)
@click.option(
    "--mode",
    type=click.Choice(["naive", "hybrid", "adaptive", "agent"], case_sensitive=False),
    default=None,
    help="Query mode (default: from config, falls back to naive).",
)
def query(wiki_id: str, question: str, top_k: int, provider: str | None, mode: str | None) -> None:
    """Query a registered wiki with a natural language question."""
    registry = _load_registry()
    vector_store = _load_vector_store()

    wiki = registry.get_wiki(wiki_id)
    if not wiki:
        click.echo(f"Error: Wiki '{wiki_id}' is not registered.", err=True)
        sys.exit(1)

    if wiki["status"] != "indexed":
        click.echo(f"Warning: Wiki '{wiki_id}' has not been indexed yet (status: {wiki['status']}).", err=True)

    config = _load_wiki_config(wiki_id)

    effective_mode = mode or config.get("adaptive", {}).get("default_mode", "naive")
    effective_mode = effective_mode.lower()

    llm = _create_llm(provider)

    click.echo(f"Querying '{wiki['name']}' (provider={llm.__class__.__name__}, mode={effective_mode})...\n")

    try:
        if effective_mode == "adaptive":
            from src.pipeline.adaptive_pipeline import AdaptiveRAGPipeline

            if resolve_retrieval_mode("naive", config) == "hybrid":
                _ensure_bm25_index(wiki_id, vector_store)
            rag_pipeline = RAGPipeline(llm=llm, vector_store=vector_store, default_top_k=top_k, config=config)
            adaptive_config = config.get("adaptive", {})
            pipeline = AdaptiveRAGPipeline(
                llm=llm,
                vector_store=vector_store,
                rag_pipeline=rag_pipeline,
                max_agent_iterations=adaptive_config.get("agent", {}).get("max_iterations", 5),
                default_top_k=top_k,
            )
            result = pipeline.query(wiki_id, question, top_k=top_k)

        elif effective_mode == "agent":
            from src.pipeline.agent import RetrievalAgent
            from src.retrieval.retriever import Retriever

            adaptive_config = config.get("adaptive", {})
            retriever = Retriever(vector_store, default_top_k=top_k)
            agent = RetrievalAgent(
                llm=llm,
                retriever=retriever,
                max_iterations=adaptive_config.get("agent", {}).get("max_iterations", 5),
            )
            result = agent.run(wiki_id, question, top_k=top_k)

        else:
            retrieval_mode = resolve_retrieval_mode(effective_mode, config)
            if retrieval_mode == "hybrid":
                _ensure_bm25_index(wiki_id, vector_store)
            pipeline = RAGPipeline(
                llm=llm,
                vector_store=vector_store,
                default_top_k=top_k,
                retrieval_mode=retrieval_mode,
                config=config,
            )
            result = pipeline.query(wiki_id, question, top_k=top_k)

    except WikiRagError as exc:
        click.echo(f"Error: {exc}", err=True)
        sys.exit(1)

    click.echo(click.style("Answer:", bold=True))
    click.echo(result["answer"])
    click.echo()

    if result.get("routing_decision"):
        click.echo(f"Routing: {result['routing_decision']}")
        click.echo()

    if result.get("tool_trace"):
        click.echo(click.style("Agent trace:", bold=True))
        for entry in result["tool_trace"]:
            args_str = ", ".join(f'{k}="{v}"' for k, v in entry.get("args", {}).items())
            click.echo(f"  [{entry['iteration']}] {entry['tool']}({args_str})")
        click.echo()

    if result.get("sources"):
        click.echo(click.style("Sources:", bold=True))
        for i, source in enumerate(result["sources"], 1):
            click.echo(f"  [{i}] {source['page_title']} -- {source['page_url']}")

    if result.get("usage"):
        usage = result["usage"]
        click.echo(f"\nTokens: {usage.get('input_tokens', '?')} in / {usage.get('output_tokens', '?')} out")


@cli.command()
@click.argument("wiki_id")
@click.option(
    "--dataset",
    type=click.Path(),
    default=None,
    help="Path to eval dataset JSONL (default: data/eval/{wiki_id}_eval.jsonl).",
)
@click.option(
    "--mode",
    type=click.Choice(["full", "retrieval", "generation"], case_sensitive=False),
    default="full",
    help="Evaluation scope (default: full).",
)
@click.option(
    "--pipeline-mode",
    type=click.Choice(["naive", "hybrid", "adaptive", "agent"], case_sensitive=False),
    default="naive",
    help="Pipeline variant to evaluate (default: naive).",
)
@click.option(
    "--provider",
    type=click.Choice(["ollama", "claude"], case_sensitive=False),
    default=None,
    help="RAG LLM provider (default: from config).",
)
@click.option(
    "--judge-provider",
    type=click.Choice(["ollama", "claude"], case_sensitive=False),
    default=None,
    help="Judge LLM provider (default: same as provider).",
)
@click.option(
    "--top-k",
    type=int,
    default=5,
    help="Number of chunks to retrieve (default: 5).",
)
@click.option(
    "--output",
    type=click.Path(),
    default=None,
    help="Write results JSON to this path.",
)
@click.option(
    "--no-mlflow",
    is_flag=True,
    default=False,
    help="Disable MLFlow logging.",
)
def eval_cmd(
    wiki_id: str,
    dataset: str | None,
    mode: str,
    pipeline_mode: str,
    provider: str | None,
    judge_provider: str | None,
    top_k: int,
    output: str | None,
    no_mlflow: bool,
) -> None:
    """Evaluate RAG pipeline quality against a ground-truth dataset."""
    from src.evaluation.dataset import EvalDataset
    from src.evaluation.generation_evaluator import GenerationEvaluator
    from src.evaluation.judge import LLMJudge
    from src.evaluation.mlflow_tracker import MLFlowTracker
    from src.evaluation.pipeline_evaluator import PipelineEvaluator
    from src.evaluation.retrieval_evaluator import RetrievalEvaluator

    registry = _load_registry()
    wiki = registry.get_wiki(wiki_id)
    if not wiki:
        click.echo(f"Error: Wiki '{wiki_id}' is not registered.", err=True)
        sys.exit(1)

    dataset_path = dataset or str(_resolve_dataset_path(wiki_id))
    try:
        eval_dataset = EvalDataset(dataset_path)
    except FileNotFoundError:
        click.echo(f"Error: Eval dataset not found: {dataset_path}", err=True)
        sys.exit(1)

    config = _load_wiki_config(wiki_id)
    eval_config = config.get("evaluation", {})

    rag_llm = _create_llm(provider)
    effective_judge_provider = judge_provider or provider or config.get("llm", {}).get("provider", "ollama")
    judge_llm = _create_llm(effective_judge_provider)

    click.echo(f"Evaluating '{wiki['name']}' ({len(eval_dataset)} samples, mode={mode}, pipeline={pipeline_mode})\n")

    vector_store = _load_vector_store()

    effective_retrieval_mode = config.get("retrieval", {}).get("mode", "vector")
    if pipeline_mode == "hybrid" or effective_retrieval_mode == "hybrid":
        effective_retrieval_mode = "hybrid"
        from src.retrieval.bm25_index import BM25Index

        bm25_index = BM25Index()
        if not bm25_index.load(wiki_id):
            click.echo(f"Building BM25 index for '{wiki_id}' from existing chunks...")
            chunks = vector_store.get_all_chunks(wiki_id)
            if chunks:
                bm25_index.build(wiki_id, chunks)
                click.echo(f"Built BM25 index: {len(chunks)} chunks.")
            else:
                click.echo(f"Warning: No chunks found for '{wiki_id}'. Hybrid retrieval may not work.", err=True)

    pipeline = RAGPipeline(
        llm=rag_llm,
        vector_store=vector_store,
        default_top_k=top_k,
        retrieval_mode=effective_retrieval_mode,
        config=config,
    )

    def query_fn(wid: str, question: str, top_k: int = top_k) -> dict:
        return pipeline.query(wid, question, top_k=top_k)

    generation_evaluator = None
    if mode in ("full", "generation"):
        generation_evaluator = GenerationEvaluator(judge=LLMJudge(llm=judge_llm))

    evaluator = PipelineEvaluator(
        retrieval_evaluator=RetrievalEvaluator(),
        generation_evaluator=generation_evaluator,
    )

    report = evaluator.evaluate(
        dataset=eval_dataset,
        wiki_id=wiki_id,
        pipeline_query_fn=query_fn,
        pipeline_mode=pipeline_mode,
        model=rag_llm.__class__.__name__,
        judge_model=judge_llm.__class__.__name__,
    )

    click.echo(click.style("Evaluation Results", bold=True))
    click.echo(f"  Samples: {report.num_samples}")
    click.echo(f"  Pipeline: {report.pipeline_mode}")

    if report.mean_scores:
        click.echo(click.style("\n  Mean Scores:", bold=True))
        for metric, value in report.mean_scores.items():
            click.echo(f"    {metric}: {value:.3f}")

    if report.scores_by_difficulty:
        click.echo(click.style("\n  Scores by Difficulty:", bold=True))
        for difficulty, scores in report.scores_by_difficulty.items():
            click.echo(f"    [{difficulty}]")
            for metric, value in scores.items():
                click.echo(f"      {metric}: {value:.3f}")

    output_path = output or str(data_path("eval", "results", f"{report.run_id}.json"))
    PipelineEvaluator.save_results(report, output_path)
    click.echo(f"\nResults saved to: {output_path}")

    if not no_mlflow:
        mlflow_experiment = eval_config.get("mlflow_experiment", "wiki-rag-evaluation")
        mlflow_uri = eval_config.get("mlflow_tracking_uri")
        tracker = MLFlowTracker(experiment_name=mlflow_experiment, tracking_uri=mlflow_uri)
        run_id = tracker.log_run(report)
        if run_id:
            click.echo(f"MLFlow run: {run_id}")


@cli.command()
@click.argument("wiki_id")
def remove(wiki_id: str) -> None:
    """Remove a wiki and its vector collection."""
    registry = _load_registry()
    vector_store = _load_vector_store()

    wiki = registry.get_wiki(wiki_id)
    if not wiki:
        click.echo(f"Error: Wiki '{wiki_id}' is not registered.", err=True)
        sys.exit(1)

    try:
        removed = registry.remove_wiki(wiki_id)
        vector_store.delete_collection(wiki_id)

        from src.knowledge.summary_store import SummaryStore

        summary_store = SummaryStore(vector_store)
        summary_store.delete_collection(wiki_id)

        config = _load_wiki_config(wiki_id)
        retrieval_mode = config.get("retrieval", {}).get("mode", "vector")
        if retrieval_mode == "hybrid":
            from src.retrieval.bm25_index import BM25Index

            bm25_index = BM25Index()
            bm25_index.delete(wiki_id)

        click.echo(f"Removed wiki: {removed['id']} -- {removed['name']}")
    except WikiRagError as exc:
        click.echo(f"Error: {exc}", err=True)
        sys.exit(1)


from src.evaluation.cli import register_quality_commands  # noqa: E402
from src.evaluation.model_fit_cli import register_model_fit_command  # noqa: E402
from src.evaluation.newcomer_cli import register_newcomer_command  # noqa: E402

register_quality_commands(cli)
register_newcomer_command(cli)
register_model_fit_command(cli)


if __name__ == "__main__":
    cli()
