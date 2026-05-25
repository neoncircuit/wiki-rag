"""Wiki ingestion orchestrator.

Fetches all pages from a registered wiki via the MediaWiki client,
preprocesses wikitext into clean text, chunks it into RAG-friendly
segments, and passes chunks to the vector store for indexing.
"""

from pathlib import Path
from typing import TYPE_CHECKING, Any, Optional

if TYPE_CHECKING:
    from src.llm.base import BaseLLM

import yaml

from src.handlers.error_handler import ErrorCategory, WikiRagError
from src.ingestion.mediawiki_client import MediaWikiClient
from src.ingestion.preprocessor import preprocess_wikitext
from src.knowledge.backlink_extractor import extract_backlinks
from src.registry.registry import WikiRegistry
from src.utils.cache import DiskCache
from src.utils.logger import get_logger
from src.utils.rate_limiter import RateLimiter
from src.utils.token_counter import count_tokens

logger = get_logger(__name__)

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
_MODEL_CONFIG_PATH = _PROJECT_ROOT / "config" / "model_config.yaml"

_DEFAULT_CHUNK_SIZE = 512
_DEFAULT_CHUNK_OVERLAP = 64


def _load_chunking_config() -> dict[str, Any]:
    """Load chunking parameters from model_config.yaml.

    Returns:
        Dict with ``chunk_size_tokens`` and ``chunk_overlap_tokens``.
    """
    try:
        with open(_MODEL_CONFIG_PATH, encoding="utf-8") as f:
            config = yaml.safe_load(f)
        return config.get("chunking", {})
    except (FileNotFoundError, yaml.YAMLError):
        return {}


class Ingestor:
    """Orchestrates the full ingestion pipeline for a registered wiki.

    Args:
        registry: Wiki registry instance for status updates.
        rate_limiter: Shared rate limiter.
        cache: Optional disk cache.
        chunk_size_tokens: Target chunk size in tokens.
        chunk_overlap_tokens: Overlap between consecutive chunks in tokens.
    """

    def __init__(
        self,
        registry: WikiRegistry,
        rate_limiter: RateLimiter | None = None,
        cache: DiskCache | None = None,
        chunk_size_tokens: int | None = None,
        chunk_overlap_tokens: int | None = None,
    ) -> None:
        self._registry = registry

        chunking_config = _load_chunking_config()
        self._chunk_size = chunk_size_tokens or chunking_config.get("chunk_size_tokens", _DEFAULT_CHUNK_SIZE)
        self._chunk_overlap = chunk_overlap_tokens or chunking_config.get(
            "chunk_overlap_tokens", _DEFAULT_CHUNK_OVERLAP
        )

        self._rate_limiter = rate_limiter or RateLimiter()
        self._cache = cache

        logger.info(
            "Ingestor initialised (chunk_size=%d, overlap=%d)",
            self._chunk_size,
            self._chunk_overlap,
        )

    def ingest(self, wiki_id: str, generate_summaries: bool = False) -> dict[str, Any]:
        """Run the full ingestion pipeline for a wiki.

        Fetches all pages, preprocesses them, chunks the text, and
        returns the chunks ready for indexing. Optionally generates
        page-level summaries.

        Args:
            wiki_id: The registered wiki slug.
            generate_summaries: If True, generate page summaries using LLM.

        Returns:
            A dict with:
            - ``wiki_id`` (str)
            - ``pages_fetched`` (int)
            - ``chunks`` (list of chunk dicts with ``text`` and ``metadata``)
            - ``summaries`` (list of summary dicts, if generate_summaries=True)

        Raises:
            WikiRagError: If the wiki is not registered or ingestion fails.
        """
        wiki = self._registry.get_wiki(wiki_id)
        if not wiki:
            raise WikiRagError(
                f"Wiki '{wiki_id}' is not registered.",
                category=ErrorCategory.VALIDATION,
            )

        self._registry.update_status(wiki_id, "registered")

        client = MediaWikiClient(
            base_url=wiki["base_url"],
            rate_limiter=self._rate_limiter,
            cache=self._cache,
        )

        titles = list(client.fetch_all_page_titles())
        logger.info("Fetched %d page titles for '%s'", len(titles), wiki_id)

        pages: list[dict[str, Any]] = []
        batch_size = 50
        for batch_start in range(0, len(titles), batch_size):
            batch_titles = titles[batch_start : batch_start + batch_size]
            batch_pages = client.fetch_pages_batch(batch_titles)
            pages.extend(batch_pages)
            if (batch_start + batch_size) % 200 == 0 or batch_start + batch_size >= len(titles):
                logger.info("Progress: %d/%d pages fetched", batch_start + len(batch_titles), len(titles))

        logger.info("Fetched content for %d/%d pages for '%s'", len(pages), len(titles), wiki_id)

        all_chunks: list[dict[str, Any]] = []
        for page in pages:
            chunks = self._chunk_page(page)
            all_chunks.extend(chunks)

        logger.info("Produced %d chunks from %d pages for '%s'", len(all_chunks), len(pages), wiki_id)

        result = {
            "wiki_id": wiki_id,
            "pages_fetched": len(pages),
            "chunks": all_chunks,
        }

        if generate_summaries:
            from src.knowledge.summarizer import WikiSummarizer

            llm = self._get_llm()
            if llm:
                summarizer = WikiSummarizer(llm)
                pages_for_summary = [
                    {"title": page["title"], "text": preprocess_wikitext(page["wikitext"])} for page in pages[:100]
                ]
                summaries = summarizer.summarize_batch(pages_for_summary)

                logger.info("Generated %d page summaries", len(summaries))
                result["summaries"] = summaries
            else:
                logger.warning("Summary generation requested but LLM not available")
                result["summaries"] = []

        return result

    def _get_llm(self) -> Optional["BaseLLM"]:
        """Get an LLM instance for summary generation.

        Reads LLM configuration from model_config.yaml and returns
        an appropriate LLM client.

        Returns:
            An LLM instance or None if configuration is invalid.
        """
        try:
            from pathlib import Path

            import yaml

            config_path = Path(__file__).resolve().parent.parent.parent / "config" / "model_config.yaml"
            with open(config_path, encoding="utf-8") as f:
                config = yaml.safe_load(f) or {}

            llm_config = config.get("llm", {})
            provider = llm_config.get("provider", "ollama")

            if provider == "ollama":
                from src.llm.ollama_client import OllamaClient

                return OllamaClient(
                    model=llm_config.get("model", "mistral"),
                    base_url=llm_config.get("base_url", "http://localhost:11434"),
                )
            elif provider == "claude":
                from src.llm.claude_client import ClaudeClient

                return ClaudeClient(
                    model=llm_config.get("model", "claude-sonnet-4-20250514"),
                )
        except Exception as exc:
            logger.warning("Failed to create LLM for summary generation: %s", exc)
            return None

    def _chunk_page(self, page: dict[str, Any]) -> list[dict[str, Any]]:
        """Preprocess and chunk a single page's wikitext.

        Args:
            page: Page dict with ``title``, ``url``, and ``wikitext``.

        Returns:
            List of chunk dicts, each with ``text`` and ``metadata``.
        """
        clean_text = preprocess_wikitext(page["wikitext"])

        if not clean_text or count_tokens(clean_text) < 10:
            return []

        backlinks = extract_backlinks(page["wikitext"], page["title"])

        token_chunks = self._split_by_tokens(clean_text)

        chunks: list[dict[str, Any]] = []
        for i, chunk_text in enumerate(token_chunks):
            chunks.append(
                {
                    "text": chunk_text,
                    "metadata": {
                        "wiki_id": None,
                        "page_title": page["title"],
                        "page_url": page["url"],
                        "chunk_index": i,
                        "page_id": page.get("page_id"),
                        "backlinks": backlinks,
                    },
                }
            )

        return chunks

    def _split_by_tokens(self, text: str) -> list[str]:
        """Split text into overlapping token-sized chunks.

        Uses tiktoken to count tokens and splits on paragraph
        boundaries where possible to keep chunks coherent.

        Args:
            text: Preprocessed plain text.

        Returns:
            List of text chunks, each approximately ``chunk_size`` tokens.
        """
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]

        chunks: list[str] = []
        current_paragraphs: list[str] = []
        current_tokens = 0

        for para in paragraphs:
            para_tokens = count_tokens(para)

            if current_tokens + para_tokens > self._chunk_size and current_paragraphs:
                chunk = "\n\n".join(current_paragraphs)
                chunks.append(chunk)

                overlap_count = 0
                overlap_paragraphs: list[str] = []
                for p in reversed(current_paragraphs):
                    p_tokens = count_tokens(p)
                    if overlap_count + p_tokens > self._chunk_overlap:
                        break
                    overlap_paragraphs.insert(0, p)
                    overlap_count += p_tokens

                current_paragraphs = overlap_paragraphs + [para]
                current_tokens = overlap_count + para_tokens
            else:
                current_paragraphs.append(para)
                current_tokens += para_tokens

        if current_paragraphs:
            chunk = "\n\n".join(current_paragraphs)
            chunks.append(chunk)

        return chunks
