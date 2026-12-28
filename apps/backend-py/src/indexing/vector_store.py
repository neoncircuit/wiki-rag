"""Vector store abstraction backed by ChromaDB.

Each registered wiki gets its own collection named by ``wiki_id``.
The interface is designed to be swappable to Qdrant or other vector
databases in the future.
"""

from pathlib import Path
from typing import Any

import chromadb
import yaml

from src.handlers.error_handler import ErrorCategory, WikiRagError
from src.utils.logger import get_logger
from src.utils.paths import config_path, data_path, resolve_repo_path

logger = get_logger(__name__)

_MODEL_CONFIG_PATH = config_path("model_config.yaml")

_DEFAULT_PERSIST_DIR = str(data_path("chroma"))


def _load_vector_store_config() -> dict:
    """Load vector store configuration from model_config.yaml.

    Returns:
        Dict with ``provider`` and ``persist_directory``.
    """
    try:
        with open(_MODEL_CONFIG_PATH, encoding="utf-8") as f:
            config = yaml.safe_load(f)
        return config.get("vector_store", {})
    except (FileNotFoundError, yaml.YAMLError):
        return {}


class VectorStore:
    """ChromaDB-backed vector store with per-wiki collections.

    Args:
        persist_directory: Directory where ChromaDB persists its data.
        embedding_function: Optional ChromaDB embedding function.  If
            ``None``, ChromaDB's default ``all-MiniLM-L6-v2`` is used.
    """

    def __init__(
        self,
        persist_directory: str | None = None,
        embedding_function: Any | None = None,
    ) -> None:
        config = _load_vector_store_config()
        persist_dir = persist_directory or config.get("persist_directory", _DEFAULT_PERSIST_DIR)
        self._persist_dir = str(resolve_repo_path(persist_dir))
        self._distance_metric = config.get("distance_metric", "cosine")

        Path(self._persist_dir).mkdir(parents=True, exist_ok=True)

        self._client = chromadb.PersistentClient(path=self._persist_dir)

        if embedding_function is not None:
            self._embedding_function = embedding_function
        elif config.get("embedding_provider") == "ollama":
            from src.indexing.ollama_embedder import OllamaEmbeddingFunction

            ollama_config = config.get("ollama", {})
            self._embedding_function = OllamaEmbeddingFunction(
                model=ollama_config.get("embedding_model", "nomic-embed-text"),
                base_url=ollama_config.get("base_url", "http://localhost:11434"),
                query_prefix=ollama_config.get("query_prefix", "search_query: "),
                document_prefix=ollama_config.get("document_prefix", "search_document: "),
            )
        else:
            self._embedding_function = chromadb.utils.embedding_functions.DefaultEmbeddingFunction()

        logger.info(
            "VectorStore initialised (persist=%s, distance=%s)",
            self._persist_dir,
            self._distance_metric,
        )

    def _collection_name(self, wiki_id: str, collection_name: str = None) -> str:
        """Convert a wiki ID to a valid ChromaDB collection name.

        ChromaDB requires collection names to be 3-63 alphanumeric
        characters.  This method sanitises the wiki slug accordingly.

        Args:
            wiki_id: The wiki slug.
            collection_name: Optional custom collection name. If provided,
                this is used instead of the sanitised wiki ID.

        Returns:
            A sanitised collection name string.
        """
        if collection_name:
            sanitized = collection_name.replace("-", "_")
            if not sanitized[0].isalpha():
                sanitized = "wiki_" + sanitized
            return sanitized[:63]
        else:
            sanitized = wiki_id.replace("-", "_")
            if not sanitized[0].isalpha():
                sanitized = "wiki_" + sanitized
            return sanitized[:63]

    def upsert_chunks(
        self,
        wiki_id: str,
        chunks: list[dict[str, Any]],
        collection_name: str = None,
    ) -> int:
        """Insert or update chunks in a wiki's collection.

        Args:
            wiki_id: The wiki slug (used for metadata).
            chunks: List of chunk dicts, each with ``text`` (str) and
                ``metadata`` (dict).
            collection_name: Optional custom collection name. If provided,
                this is used instead of the sanitised wiki ID.

        Returns:
            The number of chunks upserted.

        Raises:
            WikiRagError: On ChromaDB failures.
        """
        collection_name = self._collection_name(wiki_id, collection_name)

        try:
            collection = self._client.get_or_create_collection(
                name=collection_name,
                embedding_function=self._embedding_function,
                metadata={"hnsw:space": self._distance_metric},
            )
        except Exception as exc:
            raise WikiRagError(
                f"Failed to get/create collection '{collection_name}': {exc}",
                category=ErrorCategory.UNKNOWN,
            ) from exc

        if not chunks:
            logger.warning("No chunks to upsert for wiki '%s'", wiki_id)
            return 0

        ids = [f"{wiki_id}_{chunk['metadata']['page_title']}_{chunk['metadata']['chunk_index']}" for chunk in chunks]
        documents = [chunk["text"] for chunk in chunks]
        metadatas = [chunk["metadata"] for chunk in chunks]

        valid_indices = [i for i, doc in enumerate(documents) if doc and doc.strip()]
        if len(valid_indices) < len(chunks):
            logger.warning(
                "Skipping %d empty chunks for wiki '%s'",
                len(chunks) - len(valid_indices),
                wiki_id,
            )
        ids = [ids[i] for i in valid_indices]
        documents = [documents[i] for i in valid_indices]
        metadatas = [metadatas[i] for i in valid_indices]

        for m in metadatas:
            m["wiki_id"] = wiki_id
            for key, value in m.items():
                if isinstance(value, list) and len(value) == 0:
                    m[key] = None

        _UPSERT_BATCH = 5000
        total_upserted = 0

        for batch_start in range(0, len(chunks), _UPSERT_BATCH):
            batch_end = min(batch_start + _UPSERT_BATCH, len(chunks))
            try:
                collection.upsert(
                    ids=ids[batch_start:batch_end],
                    documents=documents[batch_start:batch_end],
                    metadatas=metadatas[batch_start:batch_end],
                )
                total_upserted += batch_end - batch_start
                logger.debug(
                    "Upserted batch %d-%d into collection '%s'",
                    batch_start,
                    batch_end,
                    collection_name,
                )
            except Exception as exc:
                raise WikiRagError(
                    f"Failed to upsert chunks for wiki '{wiki_id}': {exc}",
                    category=ErrorCategory.UNKNOWN,
                ) from exc

        logger.info("Upserted %d chunks into collection '%s'", total_upserted, collection_name)
        return total_upserted

    def query(
        self,
        wiki_id: str,
        query_text: str,
        top_k: int = 5,
        collection_name: str = None,
    ) -> list[dict[str, Any]]:
        """Search a wiki's collection for chunks similar to *query_text*.

        Args:
            wiki_id: The wiki slug.
            query_text: The search query.
            top_k: Number of results to return.
            collection_name: Optional custom collection name. If provided,
                this is used instead of the sanitised wiki ID.

        Returns:
            List of result dicts, each with ``text``, ``metadata``, and
            ``distance``.

        Raises:
            WikiRagError: If collection does not exist.
        """
        collection_name = self._collection_name(wiki_id, collection_name)

        try:
            collection = self._client.get_collection(
                name=collection_name,
                embedding_function=self._embedding_function,
            )
        except Exception as exc:
            raise WikiRagError(
                f"Collection '{collection_name}' does not exist. Has wiki '{wiki_id}' been indexed?",
                category=ErrorCategory.VALIDATION,
            ) from exc

        results = collection.query(
            query_texts=[query_text],
            n_results=top_k,
            include=["documents", "metadatas", "distances"],
        )

        output: list[dict[str, Any]] = []
        docs = results.get("documents", [[]])[0]
        metas = results.get("metadatas", [[]])[0]
        dists = results.get("distances", [[]])[0]

        for doc, meta, dist in zip(docs, metas, dists, strict=True):
            output.append(
                {
                    "text": doc,
                    "metadata": meta,
                    "distance": dist,
                }
            )

        logger.debug("Query '%s' returned %d results from '%s'", query_text, len(output), collection_name)
        return output

    def delete_collection(self, wiki_id: str, collection_name: str = None) -> bool:
        """Delete a vector collection for a wiki.

        Args:
            wiki_id: The wiki slug.
            collection_name: Optional custom collection name. If provided,
                this is used instead of the sanitised wiki ID.

        Returns:
            ``True`` if the collection was deleted, ``False`` if it
            did not exist.
        """
        collection_name = self._collection_name(wiki_id, collection_name)

        try:
            self._client.delete_collection(name=collection_name)
            logger.info("Deleted collection '%s'", collection_name)
            return True
        except Exception:
            logger.debug("Collection '%s' does not exist, nothing to delete.", collection_name)
            return False

    def get_collection(self, wiki_id: str, collection_name: str = None) -> dict[str, Any] | None:
        """Retrieve metadata about a wiki's collection.

        Args:
            wiki_id: The wiki slug.
            collection_name: Optional custom collection name. If provided,
                this is used instead of the sanitised wiki ID.

        Returns:
            A dict with ``name`` and ``count``, or ``None`` if the
            collection does not exist.
        """
        collection_name = self._collection_name(wiki_id, collection_name)

        try:
            collection = self._client.get_collection(
                name=collection_name,
                embedding_function=self._embedding_function,
            )
            return {
                "name": collection_name,
                "count": collection.count(),
            }
        except Exception:
            return None

    def get_page_chunks(self, wiki_id: str, titles: list[str]) -> list[dict[str, Any]]:
        """Fetch every chunk of the named pages from a wiki's collection.

        Args:
            wiki_id: The wiki slug.
            titles: Exact page titles.

        Returns:
            Chunk dicts with ``text`` and ``metadata``.  Pages that are not
            indexed are skipped.

        Raises:
            WikiRagError: If the collection does not exist.
        """
        if not titles:
            return []
        collection_name = self._collection_name(wiki_id)
        try:
            collection = self._client.get_collection(
                name=collection_name,
                embedding_function=self._embedding_function,
            )
        except Exception as exc:
            raise WikiRagError(
                f"Collection '{collection_name}' does not exist. Has wiki '{wiki_id}' been indexed?",
                category=ErrorCategory.VALIDATION,
            ) from exc
        result = collection.get(where={"page_title": {"$in": titles}}, include=["documents", "metadatas"])
        return [
            {"text": doc, "metadata": meta or {}}
            for doc, meta in zip(result["documents"], result["metadatas"], strict=True)
        ]

    def get_all_chunks(self, wiki_id: str, collection_name: str = None) -> list[dict[str, Any]]:
        """Extract all chunks from a wiki's collection for re-indexing.

        Args:
            wiki_id: The wiki slug.
            collection_name: Optional custom collection name. If provided,
                this is used instead of the sanitised wiki ID.

        Returns:
            A list of chunk dicts with ``text`` and ``metadata`` keys.
            Returns an empty list if the collection does not exist.
        """
        collection_name = self._collection_name(wiki_id, collection_name)

        try:
            collection = self._client.get_collection(
                name=collection_name,
                embedding_function=self._embedding_function,
            )
        except Exception:
            logger.debug("Collection '%s' does not exist.", collection_name)
            return []

        result = collection.get(include=["documents", "metadatas"])
        chunks: list[dict[str, Any]] = []
        for doc, meta in zip(result.get("documents", []), result.get("metadatas", []), strict=True):
            chunks.append({"text": doc, "metadata": meta or {}})
        logger.info("Extracted %d chunks from '%s'", len(chunks), collection_name)
        return chunks
