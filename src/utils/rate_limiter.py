"""Per-host rate limiter with configurable request rate and burst size.

Uses a token-bucket algorithm to enforce a maximum number of requests
per second per unique host. Each host gets its own independent bucket.
"""

import threading
import time
from dataclasses import dataclass, field
from typing import Dict, Optional

from src.utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class _TokenBucket:
    """Token bucket for a single host."""

    max_tokens: float
    refill_rate: float
    tokens: float = field(init=False)
    last_refill: float = field(default_factory=time.monotonic)

    def __post_init__(self) -> None:
        self.tokens = self.max_tokens

    def consume(self, tokens: int = 1) -> float:
        """Try to consume *tokens* from the bucket.

        Refills the bucket based on elapsed time, then deducts the
        requested tokens.  If insufficient tokens are available the
        caller is blocked until enough have been refilled.

        Args:
            tokens: Number of tokens to consume (default ``1``).

        Returns:
            The number of seconds the caller had to wait (``0.0`` if
            the bucket had sufficient tokens immediately).
        """
        now = time.monotonic()
        elapsed = now - self.last_refill
        self.tokens = min(self.max_tokens, self.tokens + elapsed * self.refill_rate)
        self.last_refill = now

        if self.tokens >= tokens:
            self.tokens -= tokens
            return 0.0

        deficit = tokens - self.tokens
        wait = deficit / self.refill_rate
        logger.debug("Rate limit: waiting %.2fs for host (deficit=%.2f)", wait, deficit)
        time.sleep(wait)

        self.tokens = 0.0
        self.last_refill = time.monotonic()
        return wait


class RateLimiter:
    """Per-host token-bucket rate limiter.

    Args:
        requests_per_second: Maximum sustained request rate per host.
        burst_size: Maximum number of requests allowed in a burst
            (defaults to ``requests_per_second * 2``).
    """

    def __init__(
        self,
        requests_per_second: float = 2.0,
        burst_size: Optional[float] = None,
    ) -> None:
        self._requests_per_second = requests_per_second
        self._burst_size = burst_size or requests_per_second * 2
        self._buckets: Dict[str, _TokenBucket] = {}
        self._lock = threading.Lock()

    def wait(self, host: str) -> float:
        """Block until a request to *host* is permitted.

        Args:
            host: The target host (e.g. ``"runescape.wiki"``).

        Returns:
            Seconds waited, or ``0.0`` if the request was allowed immediately.
        """
        with self._lock:
            if host not in self._buckets:
                self._buckets[host] = _TokenBucket(
                    max_tokens=self._burst_size,
                    refill_rate=self._requests_per_second,
                )
            return self._buckets[host].consume()

    def reset(self, host: Optional[str] = None) -> None:
        """Reset the token bucket for *host*, or all hosts if ``None``.

        Args:
            host: Specific host to reset.  If ``None``, every bucket is reset.
        """
        with self._lock:
            if host:
                self._buckets.pop(host, None)
            else:
                self._buckets.clear()
