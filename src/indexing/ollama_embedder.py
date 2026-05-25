"""Ollama embedding provider.

Generates embeddings via a locally running Ollama instance using its
``/api/embeddings`` endpoint.  Includes a ChromaDB-compatible
embedding function class so it can be plugged directly into
:class:`~src.indexing.vector_store.VectorStore`.
"""

import requests

from src.handlers.error_handler import ErrorCategory, WikiRagError
from src.utils.logger import get_logger

logger = get_logger(__name__)

_DEFAULT_MODEL = "nomic-embed-text"
_DEFAULT_BASE_URL = "http://localhost:11434"
_DEFAULT_TIMEOUT = 60
_DEFAULT_MAX_INPUT_CHARS = 5000
_DEFAULT_DOCUMENT_PREFIX = ""
_DEFAULT_QUERY_PREFIX = ""


class OllamaEmbedder:
    """Embedding client backed by Ollama.

    Args:
        model: Ollama embedding model name (e.g. ``"nomic-embed-text"``).
        base_url: Ollama server base URL.
        timeout: Request timeout in seconds.
        max_input_chars: Truncation limit for input text.  Text exceeding
            this length is silently truncated before embedding.
    """

    def __init__(
        self,
        model: str = _DEFAULT_MODEL,
        base_url: str = _DEFAULT_BASE_URL,
        timeout: int = _DEFAULT_TIMEOUT,
        max_input_chars: int = _DEFAULT_MAX_INPUT_CHARS,
    ) -> None:
        self._model = model
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._max_input_chars = max_input_chars
        self._embed_url = f"{self._base_url}/api/embeddings"

        logger.info(
            "OllamaEmbedder initialised (model=%s, url=%s, max_chars=%d)",
            model,
            self._base_url,
            self._max_input_chars,
        )

    @property
    def dimension(self) -> int | None:
        """Return the embedding dimension (queried dynamically).

        Returns:
            Integer dimension, or ``None`` if the model info is unavailable.
        """
        try:
            resp = requests.post(
                self._embed_url,
                json={"model": self._model, "prompt": "test"},
                timeout=self._timeout,
            )
            resp.raise_for_status()
            vec = resp.json().get("embedding", [])
            return len(vec) if vec else None
        except requests.RequestException:
            return None

    def embed(self, text: str, prefix: str = "") -> list[float]:
        """Embed a single text string.

        Args:
            text: Input text to embed.
            prefix: Optional prefix prepended before the text (e.g.
                ``"search_document: "`` or ``"search_query: "`` for
                nomic-embed-text).  The prefix counts toward the
                ``max_input_chars`` budget.

        Returns:
            A list of floats representing the embedding vector.

        Raises:
            WikiRagError: On API failure after retries.
        """
        import time

        max_content = self._max_input_chars - len(prefix)
        if max_content < 0:
            max_content = 0

        truncated_content = text[:max_content]
        full_text = prefix + truncated_content

        if len(text) > max_content:
            logger.warning(
                "Text truncated from %d to %d chars (prefix=%d chars, model=%s)",
                len(text),
                len(truncated_content),
                len(prefix),
                self._model,
            )

        max_retries = 3
        for attempt in range(max_retries):
            try:
                resp = requests.post(
                    self._embed_url,
                    json={"model": self._model, "prompt": full_text},
                    timeout=self._timeout,
                )
                resp.raise_for_status()
                embedding = resp.json()["embedding"]
                if not embedding:
                    raise WikiRagError(
                        f"Ollama returned empty embedding for text of {len(full_text)} chars",
                        category=ErrorCategory.NETWORK,
                    )
                return embedding
            except requests.exceptions.HTTPError as exc:
                if exc.response is not None and exc.response.status_code == 500:
                    body = exc.response.text[:200] if exc.response.text else "empty"
                    if "context length" in body and len(full_text) > 1000:
                        full_text = full_text[: len(full_text) // 2]
                        logger.warning(
                            "Ollama context overflow, halving text to %d chars",
                            len(full_text),
                        )
                        continue
                    if attempt < max_retries - 1:
                        logger.warning(
                            "Ollama 500 error on attempt %d/%d, retrying in 2s (body: %s)",
                            attempt + 1,
                            max_retries,
                            body,
                        )
                        time.sleep(2)
                        continue
                raise WikiRagError(
                    f"Ollama embedding request failed: {exc}",
                    category=ErrorCategory.NETWORK,
                ) from exc
            except requests.RequestException as exc:
                raise WikiRagError(
                    f"Ollama embedding request failed: {exc}",
                    category=ErrorCategory.NETWORK,
                ) from exc

    def embed_batch(self, texts: list[str], prefix: str = "") -> list[list[float]]:
        """Embed a batch of text strings sequentially.

        Uses ``/api/embeddings`` for each text individually.
        The ``/api/embed`` batch endpoint is not used because it
        concatenates all inputs, which can exceed the embedding
        model's context window.

        Args:
            texts: List of input strings.
            prefix: Optional prefix prepended to each text.

        Returns:
            A list of embedding vectors (each a list of floats).
        """
        if not texts:
            return []

        logger.debug("Embedding %d texts sequentially (prefix=%r)", len(texts), prefix)
        return [self.embed(t, prefix=prefix) for t in texts]


class OllamaEmbeddingFunction:
    """ChromaDB-compatible embedding function backed by Ollama.

    ChromaDB expects embedding functions to implement the
    ``__call__(input)`` interface.  This adapter wraps
    :class:`OllamaEmbedder` to satisfy that contract.

    Args:
        model: Ollama embedding model name.
        base_url: Ollama server base URL.
        timeout: Request timeout in seconds.
        batch_size: Sub-batch size for large input lists.
        document_prefix: Prefix prepended to document texts during
            indexing (e.g. ``"search_document: "`` for nomic-embed-text).
        query_prefix: Prefix prepended to query texts during retrieval
            (e.g. ``"search_query: "`` for nomic-embed-text).
        max_input_chars: Truncation limit per input text.
    """

    def __init__(
        self,
        model: str = _DEFAULT_MODEL,
        base_url: str = _DEFAULT_BASE_URL,
        timeout: int = _DEFAULT_TIMEOUT,
        batch_size: int = 8,
        document_prefix: str = _DEFAULT_DOCUMENT_PREFIX,
        query_prefix: str = _DEFAULT_QUERY_PREFIX,
        max_input_chars: int = _DEFAULT_MAX_INPUT_CHARS,
    ) -> None:
        self._embedder = OllamaEmbedder(
            model=model,
            base_url=base_url,
            timeout=timeout,
            max_input_chars=max_input_chars,
        )
        self._batch_size = batch_size
        self._document_prefix = document_prefix
        self._query_prefix = query_prefix

    @staticmethod
    def name() -> str:
        """Return the model name (required by ChromaDB).

        Returns:
            The Ollama model name string.
        """
        return "ollama"

    def __call__(self, input: list[str]) -> list[list[float]]:
        """Embed a list of texts (ChromaDB interface).

        ChromaDB may pass large batches.  This method splits them
        into smaller sub-batches to avoid overwhelming Ollama.
        Uses the document prefix for indexing operations.

        Args:
            input: List of text strings to embed.

        Returns:
            List of embedding vectors.
        """
        return self._embed_with_prefix(input, self._document_prefix)

    def embed_documents(self, documents: list[str] = None, input: list[str] = None) -> list[list[float]]:
        """Embed a list of documents (ChromaDB interface).

        Args:
            documents: List of text strings to embed (positional).
            input: List of text strings to embed (keyword, ChromaDB >= 1.x).

        Returns:
            List of embedding vectors.
        """
        texts = input or documents or []
        return self._embed_with_prefix(texts, self._document_prefix)

    def embed_query(self, text: str = "", input: str = "") -> list[list[float]]:
        """Embed a single query string (ChromaDB interface).

        ChromaDB 1.5.x expects this to return ``List[List[float]]``
        (a list containing one embedding vector).

        Args:
            text: Query string to embed (positional).
            input: Query string or list (keyword, ChromaDB >= 1.x
                may pass a list).

        Returns:
            A list containing one embedding vector.
        """
        if isinstance(input, list):
            query_text = input[0] if input else ""
        else:
            query_text = input or text
        return [self._embedder.embed(query_text, prefix=self._query_prefix)]

    def _embed_with_prefix(self, texts: list[str], prefix: str) -> list[list[float]]:
        """Embed texts with a given prefix, processing in sub-batches.

        Args:
            texts: List of text strings to embed.
            prefix: Prefix prepended to each text.

        Returns:
            List of embedding vectors.
        """
        all_embeddings: list[list[float]] = []
        for i in range(0, len(texts), self._batch_size):
            batch = texts[i : i + self._batch_size]
            embeddings = self._embedder.embed_batch(batch, prefix=prefix)
            all_embeddings.extend(embeddings)
        return all_embeddings
