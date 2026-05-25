"""Generic MediaWiki API client.

Compatible with Fandom wikis and independent MediaWiki instances
(e.g. runescape.wiki).  Fetches page titles with namespace filtering
and paginates through ``continue`` tokens.  All requests go through
the project :class:`~src.utils.rate_limiter.RateLimiter`.
"""

from collections.abc import Generator
from typing import Any
from urllib.parse import urljoin

import requests

from src.handlers.error_handler import (
    ErrorCategory,
    WikiRagError,
    retry_with_backoff,
)
from src.utils.cache import DiskCache
from src.utils.logger import get_logger
from src.utils.rate_limiter import RateLimiter

logger = get_logger(__name__)

_DEFAULT_TIMEOUT = 30
_DEFAULT_RATE_LIMIT = 2.0
_DEFAULT_MAX_RETRIES = 3
_DEFAULT_RETRY_BACKOFF = 1.0
_MIN_PAGE_LENGTH = 50

_ALL_PAGES_BATCH = 500
_CONTENT_BATCH = 50


class MediaWikiClient:
    """Client for the MediaWiki Action API.

    Args:
        base_url: Root URL of the MediaWiki instance
            (e.g. ``"https://runescape.wiki"``).
        rate_limiter: Shared rate limiter instance.  If ``None``, a
            default limiter is created.
        cache: Optional disk cache for API responses.
        timeout: Request timeout in seconds.
        max_retries: Maximum retry attempts on transient failures.
        retry_backoff: Base delay (seconds) for exponential backoff.
    """

    def __init__(
        self,
        base_url: str,
        rate_limiter: RateLimiter | None = None,
        cache: DiskCache | None = None,
        timeout: int = _DEFAULT_TIMEOUT,
        max_retries: int = _DEFAULT_MAX_RETRIES,
        retry_backoff: float = _DEFAULT_RETRY_BACKOFF,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._rate_limiter = rate_limiter or RateLimiter(requests_per_second=_DEFAULT_RATE_LIMIT)
        self._cache = cache
        self._timeout = timeout
        self._max_retries = max_retries
        self._retry_backoff = retry_backoff
        self._session = requests.Session()
        self._session.headers.update({"User-Agent": "wiki-rag/0.1 (RAG pipeline)"})
        self._api_url = self._detect_api_url()

        logger.info("MediaWikiClient initialised for %s", self._base_url)

    def _detect_api_url(self) -> str:
        """Probe the wiki to find the correct API endpoint.

        Fandom wikis use ``/api.php`` while standard MediaWiki instances
        use ``/w/api.php``.  This method tries both and returns the one
        that returns valid JSON.

        Returns:
            The working API URL.
        """
        candidates = [
            f"{self._base_url}/api.php",
            f"{self._base_url}/w/api.php",
        ]

        for url in candidates:
            try:
                resp = self._session.get(
                    url,
                    params={"action": "query", "list": "allpages", "aplimit": 1, "format": "json"},
                    timeout=10,
                )
                if resp.status_code == 200 and resp.headers.get("content-type", "").startswith("application/json"):
                    logger.info("Detected API endpoint: %s", url)
                    return url
            except requests.RequestException:
                continue

        logger.warning("API probe failed, falling back to /w/api.php")
        return f"{self._base_url}/w/api.php"

    @retry_with_backoff(max_retries=_DEFAULT_MAX_RETRIES, backoff_factor=_DEFAULT_RETRY_BACKOFF)
    def _api_get(self, params: dict[str, Any]) -> dict[str, Any]:
        """Execute a GET request against the MediaWiki API.

        Args:
            params: Query parameters for the API.

        Returns:
            Parsed JSON response.

        Raises:
            WikiRagError: On non-retryable API failures.
        """
        host = self._base_url.split("//")[-1].split("/")[0]
        self._rate_limiter.wait(host)

        if self._cache:
            cached = self._cache.get(self._api_url, params)
            if cached is not None:
                return cached

        try:
            resp = self._session.get(self._api_url, params=params, timeout=self._timeout)
            resp.raise_for_status()
            data = resp.json()

            if self._cache:
                self._cache.set(self._api_url, data, params)

            return data

        except requests.RequestException as exc:
            raise WikiRagError(
                f"MediaWiki API request failed: {exc}",
                category=ErrorCategory.NETWORK,
                context={"url": self._api_url, "params": params},
            ) from exc

    def fetch_all_page_titles(
        self,
        namespace: int = 0,
    ) -> Generator[str, None, None]:
        """Yield all page titles from the wiki, paginating automatically.

        Only pages in the specified namespace are returned.  Short or
        empty pages are filtered out later during content fetching.

        Args:
            namespace: MediaWiki namespace ID (``0`` = main content).

        Yields:
            Page title strings.
        """
        params: dict[str, Any] = {
            "action": "query",
            "list": "allpages",
            "apnamespace": namespace,
            "aplimit": _ALL_PAGES_BATCH,
            "apfilterredir": "nonredirects",
            "format": "json",
        }

        total_yielded = 0

        while True:
            data = self._api_get(params)
            pages = data.get("query", {}).get("allpages", [])

            for page in pages:
                title = page.get("title", "")
                if title:
                    yield title
                    total_yielded += 1

            logger.debug("Fetched batch of %d pages (total yielded: %d)", len(pages), total_yielded)

            if "continue" not in data:
                break

            cont = data["continue"]
            params.update(cont)

        logger.info("Finished fetching page titles: %d total (namespace=%d)", total_yielded, namespace)

    def fetch_page_content(self, title: str) -> dict[str, Any] | None:
        """Fetch the parsed content and metadata for a single page.

        Args:
            title: The exact page title.

        Returns:
            A dict with keys ``title``, ``url``, ``wikitext``, and
            ``html``, or ``None`` if the page does not exist.
        """
        params: dict[str, Any] = {
            "action": "parse",
            "page": title,
            "prop": "wikitext|displaytitle|links",
            "format": "json",
            "redirects": True,
        }

        data = self._api_get(params)

        if "error" in data:
            logger.warning("API error for page '%s': %s", title, data["error"].get("info", "unknown"))
            return None

        parse = data.get("parse")
        if not parse:
            logger.warning("No parse result for page '%s'", title)
            return None

        wikitext = parse.get("wikitext", {}).get("*", "")
        if not wikitext or len(wikitext.strip()) < _MIN_PAGE_LENGTH:
            logger.debug("Skipping page '%s': too short or empty", title)
            return None

        return {
            "title": parse.get("title", title),
            "display_title": parse.get("displaytitle", title),
            "url": urljoin(self._base_url, f"/wiki/{title.replace(' ', '_')}"),
            "wikitext": wikitext,
            "page_id": parse.get("pageid"),
        }

    def fetch_pages_batch(self, titles: list[str]) -> list[dict[str, Any]]:
        """Fetch content for multiple pages in a single API call.

        Args:
            titles: List of page titles (max ``_CONTENT_BATCH``).

        Returns:
            List of page content dicts (same shape as
            :meth:`fetch_page_content`).
        """
        results: list[dict[str, Any]] = []

        params: dict[str, Any] = {
            "action": "query",
            "prop": "revisions",
            "rvprop": "content",
            "rvslots": "main",
            "format": "json",
            "titles": "|".join(titles),
        }

        data = self._api_get(params)
        pages = data.get("query", {}).get("pages", {})

        for page_id, page_data in pages.items():
            if "missing" in page_data:
                continue

            title = page_data.get("title", "")
            revisions = page_data.get("revisions", [])
            if not revisions:
                continue

            wikitext = revisions[0].get("slots", {}).get("main", {}).get("*", "")
            if not wikitext or len(wikitext.strip()) < _MIN_PAGE_LENGTH:
                continue

            results.append(
                {
                    "title": title,
                    "url": urljoin(self._base_url, f"/wiki/{title.replace(' ', '_')}"),
                    "wikitext": wikitext,
                    "page_id": page_id,
                }
            )

        return results
