"""Ollama LLM client implementation.

Connects to a locally running Ollama instance via its HTTP API.
No API key required -- Ollama serves on ``localhost:11434`` by default.
"""

from typing import Any, Dict, List, Optional

import requests

from src.llm.base import BaseLLM, LLMError
from src.utils.logger import get_logger

logger = get_logger(__name__)

_DEFAULT_MODEL = "mistral"
_DEFAULT_BASE_URL = "http://localhost:11434"
_DEFAULT_TIMEOUT = 120
_DEFAULT_NUM_CTX = 8192
_DEFAULT_REPEAT_PENALTY = 1.15


class OllamaClient(BaseLLM):
    """Ollama LLM client for local inference.

    Args:
        model: Ollama model name (e.g. ``"mistral"``, ``"llama3"``).
        base_url: Ollama server base URL.
        timeout: Request timeout in seconds (models can be slow locally).
        num_ctx: Context window size for the model.  Must be large enough
            to hold the system prompt, RAG context, question, and response.
        repeat_penalty: Penalty for repeating tokens (1.0 = disabled).
    """

    def __init__(
        self,
        model: str = _DEFAULT_MODEL,
        base_url: str = _DEFAULT_BASE_URL,
        timeout: int = _DEFAULT_TIMEOUT,
        num_ctx: int = _DEFAULT_NUM_CTX,
        repeat_penalty: float = _DEFAULT_REPEAT_PENALTY,
    ) -> None:
        self._model = model
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._num_ctx = num_ctx
        self._repeat_penalty = repeat_penalty
        self._chat_url = f"{self._base_url}/api/chat"
        self._tags_url = f"{self._base_url}/api/tags"

        if not self._check_connection():
            raise LLMError(
                f"Cannot connect to Ollama at {self._base_url}. "
                f"Ensure Ollama is running (e.g. `ollama serve`).",
                provider="ollama",
            )

        available = self._list_models()
        model_names = [m["name"] for m in available]
        if not any(model in m for m in model_names):
            raise LLMError(
                f"Model '{model}' not found in Ollama. Available: {model_names}. "
                f"Pull it with: ollama pull {model}",
                provider="ollama",
            )

        logger.info(
            "OllamaClient initialised (model=%s, url=%s, num_ctx=%d)",
            model, self._base_url, self._num_ctx,
        )

    def _check_connection(self) -> bool:
        """Check if the Ollama server is reachable.

        Returns:
            ``True`` if the server responds to a tags listing request.
        """
        try:
            resp = requests.get(self._tags_url, timeout=5)
            return resp.status_code == 200
        except requests.RequestException:
            return False

    def _list_models(self) -> List[Dict[str, Any]]:
        """List locally available Ollama models.

        Returns:
            List of model dicts from the Ollama API.
        """
        try:
            resp = requests.get(self._tags_url, timeout=10)
            resp.raise_for_status()
            return resp.json().get("models", [])
        except requests.RequestException as exc:
            raise LLMError(
                f"Failed to list Ollama models: {exc}",
                provider="ollama",
            ) from exc

    def _build_options(
        self,
        max_tokens: int = 1024,
        temperature: float = 0.3,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """Build the Ollama options payload.

        Args:
            max_tokens: Max response tokens (mapped to ``num_predict``).
            temperature: Sampling temperature.
            **kwargs: Additional options that override defaults.

        Returns:
            Options dict ready for the Ollama API.
        """
        options: Dict[str, Any] = {
            "num_predict": max_tokens,
            "temperature": temperature,
            "num_ctx": self._num_ctx,
            "repeat_penalty": self._repeat_penalty,
        }
        options.update(kwargs.get("options", {}))
        return options

    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: int = 1024,
        temperature: float = 0.3,
        **kwargs: Any,
    ) -> str:
        """Send a prompt to Ollama and return the text response.

        Args:
            prompt: User prompt.
            system_prompt: Optional system message.
            max_tokens: Max response tokens (mapped to ``num_predict``).
            temperature: Sampling temperature.
            **kwargs: Additional Ollama parameters.

        Returns:
            Ollama's text response.

        Raises:
            LLMError: On API failure.
        """
        result = self.generate_with_sources(
            prompt=prompt,
            system_prompt=system_prompt,
            max_tokens=max_tokens,
            temperature=temperature,
            **kwargs,
        )
        return result["response"]

    def generate_with_sources(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: int = 1024,
        temperature: float = 0.3,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """Generate a response and return it with usage metadata.

        Args:
            prompt: User prompt.
            system_prompt: Optional system message.
            max_tokens: Max response tokens.
            temperature: Sampling temperature.
            **kwargs: Additional Ollama parameters.

        Returns:
            Dict with ``"response"`` (str) and ``"usage"`` (eval count
            and prompt eval count).
        """
        messages: List[Dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload: Dict[str, Any] = {
            "model": self._model,
            "messages": messages,
            "stream": False,
            "options": self._build_options(max_tokens, temperature, **kwargs),
        }

        try:
            resp = requests.post(self._chat_url, json=payload, timeout=self._timeout)
            resp.raise_for_status()
            data = resp.json()

            text = data.get("message", {}).get("content", "")
            eval_count = data.get("eval_count", 0)
            prompt_eval_count = data.get("prompt_eval_count", 0)

            logger.debug(
                "Ollama response: %d chars (prompt_eval=%d, eval=%d)",
                len(text),
                prompt_eval_count,
                eval_count,
            )

            return {
                "response": text,
                "usage": {
                    "input_tokens": prompt_eval_count,
                    "output_tokens": eval_count,
                },
            }

        except requests.RequestException as exc:
            raise LLMError(
                f"Ollama API error: {exc}",
                provider="ollama",
                status_code=getattr(exc.response, "status_code", None) if hasattr(exc, "response") else None,
            ) from exc
