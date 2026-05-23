"""Wiki page summarization using LLM.

Generates dense, factual summaries of wiki pages for
two-stage retrieval (page-level then chunk-level).
"""

from typing import Dict, List

from src.llm.base import BaseLLM
from src.utils.logger import get_logger

logger = get_logger(__name__)

_DEFAULT_SUMMARY_LENGTH = "3-5 sentences"
_DEFAULT_TEMPERATURE = 0.2


class WikiSummarizer:
    """Generates summaries of wiki pages using LLM.

    Summaries are dense, factual overviews suitable for
    page-level retrieval before diving into detailed chunks.

    Args:
        llm: LLM provider for generating summaries.
    """

    def __init__(self, llm: BaseLLM) -> None:
        self._llm = llm
        logger.info("WikiSummarizer initialised")

    def summarize_page(
        self,
        page_title: str,
        page_text: str,
        max_sentences: int = 5,
    ) -> str:
        """Generate a concise summary of a single page.

        Args:
            page_title: Title of the wiki page.
            page_text: Content text of the page (already preprocessed).
            max_sentences: Maximum number of sentences in summary (default: 5).

        Returns:
            A concise summary string.
        """
        logger.info("Summarizing page '%s'", page_title[:50])

        system_prompt = (
            "You are a wiki page summarizer. "
            "Generate a dense, factual summary of the provided page content. "
            f"The summary should be {_DEFAULT_SUMMARY_LENGTH}. "
            "Focus on the main topic, key facts, and essential information. "
            "Avoid lists, details, or minor information. "
            "Return only the summary, with no introduction or explanation."
        )

        user_prompt = (
            f"Page title: {page_title}\n\n"
            f"Page content:\n{page_text}\n\n"
            f"Generate a concise summary:"
        )

        try:
            summary = self._llm.generate(
                prompt=user_prompt,
                system_prompt=system_prompt,
                temperature=_DEFAULT_TEMPERATURE,
                max_tokens=256,
            )
        except Exception as exc:
            logger.warning("Summarization failed for page '%s': %s", page_title[:50], exc)
            return ""

        logger.info(
            "Summary generated for page '%s' (length=%d chars)",
            page_title[:50],
            len(summary),
        )

        return summary

    def summarize_batch(
        self,
        pages: List[Dict[str, str]],
        max_sentences: int = 5,
    ) -> List[Dict[str, str]]:
        """Generate summaries for multiple pages in one batch.

        Args:
            pages: List of page dicts with `title` and `text` keys.
            max_sentences: Maximum number of sentences per summary.

        Returns:
            List of dicts with `title` and `summary` keys.
        """
        logger.info("Summarizing batch of %d pages", len(pages))

        results = []

        for page in pages:
            page_title = page.get("title", "")
            page_text = page.get("text", "")

            if not page_title or not page_text:
                logger.warning("Skipping page with missing title or text")
                continue

            summary = self.summarize_page(page_title, page_text, max_sentences)

            if summary:
                results.append({
                    "title": page_title,
                    "summary": summary,
                })

        logger.info("Batch summarization complete: %d/%d summaries generated", len(results), len(pages))

        return results
