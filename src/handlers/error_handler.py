"""Structured error handling with retry logic and error classification."""

import functools
import time
from enum import Enum
from typing import Any, Callable, Dict, Optional, Type, TypeVar

from src.utils.logger import get_logger

logger = get_logger(__name__)

F = TypeVar("F", bound=Callable[..., Any])


class ErrorCategory(Enum):
    """Classification of error types for consistent handling."""

    NETWORK = "network"
    API = "api"
    VALIDATION = "validation"
    FILESYSTEM = "filesystem"
    LLM = "llm"
    UNKNOWN = "unknown"


class WikiRagError(Exception):
    """Base exception for all wiki-rag errors.

    Attributes:
        category: Semantic classification of the error.
        context: Additional context dictionary for debugging.
    """

    def __init__(
        self,
        message: str,
        category: ErrorCategory = ErrorCategory.UNKNOWN,
        context: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.category = category
        self.context = context or {}
        super().__init__(message)


def classify_exception(exc: Exception) -> ErrorCategory:
    """Map a Python exception to an ErrorCategory.

    Args:
        exc: The exception to classify.

    Returns:
        The corresponding ErrorCategory.
    """
    exc_type = type(exc).__module__ + "." + type(exc).__name__

    if "requests" in exc_type or "httpx" in exc_type or "urllib" in exc_type:
        return ErrorCategory.NETWORK
    if "anthropic" in exc_type or "openai" in exc_type:
        return ErrorCategory.LLM
    if "FileNotFoundError" in exc_type or "PermissionError" in exc_type or "OSError" in exc_type:
        return ErrorCategory.FILESYSTEM
    if "ValueError" in exc_type or "TypeError" in exc_type or "KeyError" in exc_type:
        return ErrorCategory.VALIDATION

    return ErrorCategory.UNKNOWN


def handle_error(
    message: Optional[str] = None,
    category: Optional[ErrorCategory] = None,
    reraise: bool = True,
) -> Callable[[F], F]:
    """Decorator that catches exceptions, logs them, and optionally re-raises.

    Args:
        message: Custom error message.  Falls back to the original
            exception message if not provided.
        category: Explicit error category.  If ``None``, the exception
            is auto-classified via :func:`classify_exception`.
        reraise: If ``True``, the original exception is re-raised as a
            :class:`WikiRagError`.  If ``False``, the function returns
            ``None`` on error.

    Returns:
        A decorator function.
    """

    def decorator(func: F) -> F:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            try:
                return func(*args, **kwargs)
            except WikiRagError:
                raise
            except Exception as exc:
                cat = category or classify_exception(exc)
                msg = message or str(exc)
                logger.error(
                    "[%s] %s in %s: %s",
                    cat.value.upper(),
                    type(exc).__name__,
                    func.__qualname__,
                    msg,
                    exc_info=True,
                )
                if reraise:
                    raise WikiRagError(msg, category=cat, context={"original_type": type(exc).__name__}) from exc
                return None

        return wrapper  # type: ignore[return-value]

    return decorator


def retry_with_backoff(
    max_retries: int = 3,
    backoff_factor: float = 1.0,
    retryable_exceptions: Optional[Type[Exception] | tuple[Type[Exception], ...]] = None,
) -> Callable[[F], F]:
    """Decorator that retries a function with exponential backoff.

    Args:
        max_retries: Maximum number of retry attempts.
        backoff_factor: Base delay in seconds.  Actual delay is
            ``backoff_factor * (2 ** attempt)``.
        retryable_exceptions: Exception types that trigger a retry.
            Defaults to ``(Exception,)`` -- i.e. retry on anything.

    Returns:
        A decorator function.
    """
    if retryable_exceptions is None:
        retryable_exceptions = (Exception,)

    def decorator(func: F) -> F:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            last_exc: Optional[Exception] = None
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except retryable_exceptions as exc:
                    last_exc = exc
                    if attempt == max_retries:
                        break
                    delay = backoff_factor * (2 ** attempt)
                    logger.warning(
                        "Retry %d/%d for %s after %.1fs: %s",
                        attempt + 1,
                        max_retries,
                        func.__qualname__,
                        delay,
                        exc,
                    )
                    time.sleep(delay)
            raise last_exc  # type: ignore[misc]

        return wrapper  # type: ignore[return-value]

    return decorator
