"""Claude (Anthropic) LLM client implementation."""

import os
from typing import Any, Dict, Optional

import anthropic

from src.llm.base import BaseLLM, LLMError
from src.utils.logger import get_logger

logger = get_logger(__name__)

_DEFAULT_MODEL = "claude-sonnet-4-20250514"
_DEFAULT_MAX_TOKENS = 1024
_DEFAULT_TEMPERATURE = 0.3


class ClaudeClient(BaseLLM):
    """Anthropic Claude LLM client.

    Reads ``ANTHROPIC_API_KEY`` from the environment.

    Args:
        model: Claude model identifier.
        max_tokens: Default max response tokens.
        temperature: Default sampling temperature.
        api_key: Explicit API key.  Falls back to the
            ``ANTHROPIC_API_KEY`` environment variable.
    """

    def __init__(
        self,
        model: str = _DEFAULT_MODEL,
        max_tokens: int = _DEFAULT_MAX_TOKENS,
        temperature: float = _DEFAULT_TEMPERATURE,
        api_key: Optional[str] = None,
    ) -> None:
        self._model = model
        self._max_tokens = max_tokens
        self._temperature = temperature

        key = api_key or os.getenv("ANTHROPIC_API_KEY")
        if not key:
            raise LLMError(
                "ANTHROPIC_API_KEY is required. Set it in .env or pass api_key.",
                provider="anthropic",
            )

        self._client = anthropic.Anthropic(api_key=key)
        logger.info("ClaudeClient initialised with model=%s", model)

    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: int = _DEFAULT_MAX_TOKENS,
        temperature: float = _DEFAULT_TEMPERATURE,
        **kwargs: Any,
    ) -> str:
        """Send a prompt to Claude and return the text response.

        Args:
            prompt: User prompt.
            system_prompt: Optional system message.
            max_tokens: Max tokens in the response.
            temperature: Sampling temperature.
            **kwargs: Forwarded to the Anthropic API.

        Returns:
            Claude's text response.

        Raises:
            LLMError: On API failure.
        """
        try:
            kwargs_params: Dict[str, Any] = {
                "model": self._model,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "messages": [{"role": "user", "content": prompt}],
            }
            if system_prompt:
                kwargs_params["system"] = system_prompt
            kwargs_params.update(kwargs)

            response = self._client.messages.create(**kwargs_params)

            text = response.content[0].text
            logger.debug("Claude response: %d chars", len(text))
            return text

        except anthropic.APIError as exc:
            raise LLMError(
                f"Claude API error: {exc}",
                provider="anthropic",
                status_code=getattr(exc, "status_code", None),
            ) from exc
        except Exception as exc:
            raise LLMError(
                f"Unexpected Claude error: {exc}",
                provider="anthropic",
            ) from exc

    def generate_with_sources(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: int = _DEFAULT_MAX_TOKENS,
        temperature: float = _DEFAULT_TEMPERATURE,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """Generate a response and return it with usage metadata.

        Args:
            prompt: User prompt.
            system_prompt: Optional system message.
            max_tokens: Max response tokens.
            temperature: Sampling temperature.
            **kwargs: Forwarded to the Anthropic API.

        Returns:
            Dict with ``"response"`` (str) and ``"usage"`` (input/output
            token counts).
        """
        try:
            kwargs_params: Dict[str, Any] = {
                "model": self._model,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "messages": [{"role": "user", "content": prompt}],
            }
            if system_prompt:
                kwargs_params["system"] = system_prompt
            kwargs_params.update(kwargs)

            response = self._client.messages.create(**kwargs_params)

            text = response.content[0].text
            usage = {
                "input_tokens": response.usage.input_tokens,
                "output_tokens": response.usage.output_tokens,
            }
            logger.debug(
                "Claude response: %d chars (in=%d, out=%d tokens)",
                len(text),
                usage["input_tokens"],
                usage["output_tokens"],
            )
            return {"response": text, "usage": usage}

        except anthropic.APIError as exc:
            raise LLMError(
                f"Claude API error: {exc}",
                provider="anthropic",
                status_code=getattr(exc, "status_code", None),
            ) from exc
