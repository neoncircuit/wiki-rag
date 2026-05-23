"""Token counting wrapper around tiktoken.

Provides a simple interface for counting tokens in text using
cl100k_base encoding (used by GPT-4 / text-embedding models).
"""

from typing import List

import tiktoken

from src.utils.logger import get_logger

logger = get_logger(__name__)

_ENCODING_NAME = "cl100k_base"
_encoding: tiktoken.Encoding | None = None


def _get_encoding() -> tiktoken.Encoding:
    """Lazy-load and cache the tiktoken encoding instance.

    Returns:
        A ``tiktoken.Encoding`` object.
    """
    global _encoding
    if _encoding is None:
        logger.debug("Loading tiktoken encoding: %s", _ENCODING_NAME)
        _encoding = tiktoken.get_encoding(_ENCODING_NAME)
    return _encoding


def count_tokens(text: str) -> int:
    """Count the number of tokens in *text*.

    Args:
        text: The input text to measure.

    Returns:
        Integer token count.
    """
    return len(_get_encoding().encode(text))


def count_tokens_batch(texts: List[str]) -> List[int]:
    """Count tokens for a batch of strings.

    Args:
        texts: List of input strings.

    Returns:
        List of integer token counts, one per input string.
    """
    enc = _get_encoding()
    return [len(enc.encode(t)) for t in texts]
