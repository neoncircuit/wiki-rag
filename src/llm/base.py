"""Abstract base class for LLM providers.

All LLM implementations (Claude, GPT, etc.) must implement this
interface so the RAG pipeline can swap providers without modification.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional


class BaseLLM(ABC):
    """Abstract base class that every LLM provider must extend."""

    @abstractmethod
    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: int = 1024,
        temperature: float = 0.3,
        **kwargs: Any,
    ) -> str:
        """Generate a completion from the language model.

        Args:
            prompt: The user prompt / question.
            system_prompt: Optional system-level instruction.
            max_tokens: Maximum tokens in the response.
            temperature: Sampling temperature (``0.0`` = deterministic).
            **kwargs: Additional provider-specific parameters.

        Returns:
            The model's text response as a string.

        Raises:
            LLMError: If the API call fails.
        """
        ...

    @abstractmethod
    def generate_with_sources(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: int = 1024,
        temperature: float = 0.3,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """Generate a completion and return structured metadata.

        Args:
            prompt: The user prompt / question.
            system_prompt: Optional system-level instruction.
            max_tokens: Maximum tokens in the response.
            temperature: Sampling temperature.
            **kwargs: Additional provider-specific parameters.

        Returns:
            A dict with at least ``"response"`` (str) and optionally
            ``"usage"`` (token usage metadata).
        """
        ...


class LLMError(Exception):
    """Raised when an LLM provider API call fails."""

    def __init__(self, message: str, provider: str = "", status_code: Optional[int] = None) -> None:
        self.provider = provider
        self.status_code = status_code
        super().__init__(message)
