"""CLI entry point for the Multi-Wiki RAG system.

Provides commands for registering wikis, running ingestion, querying
with natural language, and managing the registry.  Defaults to Ollama
for local LLM inference -- use ``--provider claude`` to switch to
Anthropic Claude (requires ``ANTHROPIC_API_KEY``).
"""

import sys
from pathlib import Path
from typing import Optional

import click
import yaml
from dotenv import load_dotenv

_PROJECT_ROOT = Path(__file__).resolve().parent

load_dotenv(_PROJECT_ROOT / ".env")

from src.handlers.error_handler import WikiRagError, ErrorCategory
from src.indexing.vector_store import VectorStore
from src.ingestion.ingestor import Ingestor
from src.llm.base import BaseLLM, LLMError
from src.pipeline.rag_pipeline import RAGPipeline
from src.registry.registry import WikiRegistry
from src.utils.logger import get_logger, setup_logging
from src.utils.rate_limiter import RateLimiter
from src.utils.cache import DiskCache

setup_logging()
logger = get_logger(__name__)

_MODEL_CONFIG_PATH = _PROJECT_ROOT / "config" / "model_config.yaml"


def _load_config() -> dict:
    """Load model configuration from YAML.

    Returns:
        Parsed configuration dictionary.
    """
    try:
        with open(_MODEL_CONFIG_PATH, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except (FileNotFoundError, yaml.YAMLError):
        return {}


def _create_llm(provider: Optional[str] = None) -> BaseLLM:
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
            raise click.ClickException(str(exc))

    elif provider == "claude" or provider == "anthropic":
        from src.llm.claude_client import ClaudeClient

        try:
            return ClaudeClient(
                model=llm_config.get("model", "claude-sonnet-4-20250514"),
            )
        except LLMError as exc:
            raise click.ClickException(str(exc))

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

        config = _load_config()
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


@click.command()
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
def query(wiki_id: str, question: str, top_k: int, provider: Optional[str], mode: Optional[str]) -> None:
    """Query a registered wiki with a natural language question."""
    registry = _load_registry()
    vector_store = _load_vector_store()

    wiki = registry.get_wiki(wiki_id)
    if not wiki:
        click.echo(f"Error: Wiki '{wiki_id}' is not registered.", err=True)
        sys.exit(1)

    if wiki["status"] != "indexed":
        click.echo(f"Warning: Wiki '{wiki_id}' has not been indexed yet (status: {wiki['status']}).", err=True)

    config = _load_config()

    effective_mode = mode or config.get("adaptive", {}).get("default_mode", "naive")
    effective_mode = effective_mode.lower()

    llm = _create_llm(provider)

    click.echo(f"Querying '{wiki['name']}' (provider={llm.__class__.__name__}, mode={effective_mode})...\n")

    try:
        if effective_mode == "adaptive":
            from src.pipeline.adaptive_pipeline import AdaptiveRAGPipeline
            from src.pipeline.query_classifier import QueryClassifier

            rag_pipeline = RAGPipeline(llm=llm, vector_store=vector_store, default_top_k=top_k)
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

        elif effective_mode == "hybrid":
            pipeline = RAGPipeline(llm=llm, vector_store=vector_store, default_top_k=top_k, retrieval_mode="hybrid")
            result = pipeline.query(wiki_id, question, top_k=top_k)

        else:
            pipeline = RAGPipeline(llm=llm, vector_store=vector_store, default_top_k=top_k, retrieval_mode="vector")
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
            args_str = ", ".join(f"{k}=\"{v}\"" for k, v in entry.get("args", {}).items())
            click.echo(f"  [{entry['iteration']}] {entry['tool']}({args_str})")
        click.echo()

    if result.get("sources"):
        click.echo(click.style("Sources:", bold=True))
        for i, source in enumerate(result["sources"], 1):
            click.echo(f"  [{i}] {source['page_title']} -- {source['page_url']}")

    if result.get("usage"):
        usage = result["usage"]
        click.echo(
            f"\nTokens: {usage.get('input_tokens', '?')} in / {usage.get('output_tokens', '?')} out"
        )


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

        config = _load_config()
        retrieval_mode = config.get("retrieval", {}).get("mode", "vector")
        if retrieval_mode == "hybrid":
            from src.retrieval.bm25_index import BM25Index

            bm25_index = BM25Index()
            bm25_index.delete(wiki_id)

        click.echo(f"Removed wiki: {removed['id']} -- {removed['name']}")
    except WikiRagError as exc:
        click.echo(f"Error: {exc}", err=True)
        sys.exit(1)


if __name__ == "__main__":
    cli()
