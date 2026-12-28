"""Local disk cache for API responses.

Provides a simple file-based cache keyed by a hashed version of the
request URL and parameters.  Useful for avoiding redundant MediaWiki
API calls during development and testing.
"""

import hashlib
import json
import time
from pathlib import Path
from typing import Any

from src.utils.logger import get_logger
from src.utils.paths import data_path, resolve_repo_path

logger = get_logger(__name__)

_DEFAULT_CACHE_DIR = data_path("cache")
_DEFAULT_TTL_SECONDS = 86400


class DiskCache:
    """File-based cache with configurable TTL.

    Args:
        cache_dir: Directory where cached responses are stored.
            Defaults to ``data/cache``.
        ttl_seconds: Time-to-live for cached entries in seconds.
            Defaults to ``86400`` (24 hours).  Set to ``0`` to disable
            expiry.
    """

    def __init__(
        self,
        cache_dir: Path = _DEFAULT_CACHE_DIR,
        ttl_seconds: int = _DEFAULT_TTL_SECONDS,
    ) -> None:
        self._cache_dir = resolve_repo_path(cache_dir)
        self._ttl = ttl_seconds
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        logger.debug("DiskCache initialised at %s (ttl=%ds)", self._cache_dir, self._ttl)

    def _cache_key(self, url: str, params: dict[str, Any] | None = None) -> str:
        """Generate a deterministic cache key from URL and params.

        Args:
            url: The request URL.
            params: Optional query parameters.

        Returns:
            A hexadecimal SHA-256 hash string.
        """
        raw = url
        if params:
            raw += json.dumps(params, sort_keys=True)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def _cache_path(self, key: str) -> Path:
        """Return the file path for a given cache key.

        Args:
            key: Cache key string.

        Returns:
            Path to the cache file.
        """
        return self._cache_dir / f"{key}.json"

    def get(self, url: str, params: dict[str, Any] | None = None) -> Any | None:
        """Retrieve a cached response if it exists and has not expired.

        Args:
            url: The request URL used as part of the cache key.
            params: Optional query parameters used as part of the cache key.

        Returns:
            The cached JSON-decoded value, or ``None`` on miss / expiry.
        """
        key = self._cache_key(url, params)
        path = self._cache_path(key)

        if not path.exists():
            return None

        try:
            with open(path, encoding="utf-8") as f:
                entry = json.load(f)

            if self._ttl > 0:
                age = time.time() - entry.get("timestamp", 0)
                if age > self._ttl:
                    logger.debug("Cache expired for %s (age=%.0fs)", url, age)
                    path.unlink(missing_ok=True)
                    return None

            logger.debug("Cache hit for %s", url)
            return entry.get("data")
        except (json.JSONDecodeError, KeyError) as exc:
            logger.warning("Corrupt cache entry for %s: %s", url, exc)
            path.unlink(missing_ok=True)
            return None

    def set(
        self,
        url: str,
        data: Any,
        params: dict[str, Any] | None = None,
    ) -> None:
        """Store a response in the cache.

        Args:
            url: The request URL used as part of the cache key.
            data: The value to cache (must be JSON-serialisable).
            params: Optional query parameters used as part of the cache key.
        """
        key = self._cache_key(url, params)
        path = self._cache_path(key)

        try:
            entry = {"timestamp": time.time(), "data": data}
            with open(path, "w", encoding="utf-8") as f:
                json.dump(entry, f, ensure_ascii=False)
            logger.debug("Cached response for %s", url)
        except (TypeError, OSError) as exc:
            logger.warning("Failed to cache response for %s: %s", url, exc)

    def clear(self) -> int:
        """Remove all cached entries.

        Returns:
            The number of entries deleted.
        """
        count = 0
        for path in self._cache_dir.glob("*.json"):
            path.unlink(missing_ok=True)
            count += 1
        logger.debug("Cleared %d cache entries", count)
        return count

    def size(self) -> int:
        """Return the number of cached entries.

        Returns:
            Integer count of cached files.
        """
        return len(list(self._cache_dir.glob("*.json")))
