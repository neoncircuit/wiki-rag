"""Wiki registry CRUD operations and YAML persistence.

Manages the set of registered wikis, each identified by a unique slug.
Registry state is persisted to ``data/registry.yaml`` so it survives
process restarts.
"""

import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from src.handlers.error_handler import ErrorCategory, WikiRagError, handle_error
from src.utils.logger import get_logger
from src.utils.paths import data_path, resolve_repo_path

logger = get_logger(__name__)

_DEFAULT_REGISTRY_PATH = data_path("registry.yaml")

_VALID_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9\-]{1,48}[a-z0-9]$|^[a-z0-9]{1,50}$")

VALID_STATUSES = ("registered", "indexed", "error")


def _validate_wiki_id(wiki_id: str) -> None:
    """Validate that a wiki ID is a well-formed slug.

    Args:
        wiki_id: The candidate wiki ID.

    Raises:
        WikiRagError: If the ID is invalid.
    """
    if not wiki_id or len(wiki_id) > 50:
        raise WikiRagError(
            f"wiki_id must be 1-50 characters: '{wiki_id}'",
            category=ErrorCategory.VALIDATION,
        )
    if not _VALID_ID_PATTERN.match(wiki_id):
        raise WikiRagError(
            f"wiki_id must contain only lowercase alphanumeric characters and hyphens: '{wiki_id}'",
            category=ErrorCategory.VALIDATION,
        )


def _validate_base_url(base_url: str) -> None:
    """Validate that a base URL looks like a valid MediaWiki root.

    Args:
        base_url: The candidate base URL.

    Raises:
        WikiRagError: If the URL is invalid.
    """
    if not base_url.startswith(("http://", "https://")):
        raise WikiRagError(
            f"base_url must start with http:// or https://: '{base_url}'",
            category=ErrorCategory.VALIDATION,
        )
    base_url_stripped = base_url.rstrip("/")
    if "." not in base_url_stripped.split("//")[-1]:
        raise WikiRagError(
            f"base_url does not look like a valid hostname: '{base_url}'",
            category=ErrorCategory.VALIDATION,
        )


class WikiRegistry:
    """CRUD registry for wiki sources, persisted to YAML.

    Args:
        registry_path: Path to the YAML file that stores registry state.
            Defaults to ``data/registry.yaml``.
    """

    def __init__(self, registry_path: Path = _DEFAULT_REGISTRY_PATH) -> None:
        self._registry_path = resolve_repo_path(registry_path)
        self._registry_path.parent.mkdir(parents=True, exist_ok=True)
        self._wikis: dict[str, dict[str, Any]] = {}
        self._load()

    @handle_error(message="Failed to load registry from disk", reraise=True)
    def _load(self) -> None:
        """Load registry state from the YAML file.

        Creates an empty registry file if none exists.
        """
        if not self._registry_path.exists():
            logger.info("No registry file found at %s — starting fresh.", self._registry_path)
            self._save()
            return

        with open(self._registry_path, encoding="utf-8") as f:
            data = yaml.safe_load(f)

        if data and isinstance(data, dict):
            self._wikis = data
            logger.info("Loaded %d registered wiki(s) from %s", len(self._wikis), self._registry_path)
        else:
            self._wikis = {}

    def _save(self) -> None:
        """Persist current registry state to the YAML file."""
        with open(self._registry_path, "w", encoding="utf-8") as f:
            yaml.dump(self._wikis, f, default_flow_style=False, sort_keys=False, allow_unicode=True)
        logger.debug("Registry saved to %s", self._registry_path)

    def register(self, wiki_id: str, name: str, base_url: str) -> dict[str, Any]:
        """Register a new wiki.

        Args:
            wiki_id: Unique slug identifier (e.g. ``"runescape"``).
            name: Human-readable display name.
            base_url: MediaWiki root URL (e.g. ``"https://runescape.wiki"``).

        Returns:
            The created wiki entry dict.

        Raises:
            WikiRagError: If validation fails or the wiki is already registered.
        """
        wiki_id = wiki_id.strip().lower()
        _validate_wiki_id(wiki_id)
        _validate_base_url(base_url)

        if wiki_id in self._wikis:
            raise WikiRagError(
                f"Wiki '{wiki_id}' is already registered.",
                category=ErrorCategory.VALIDATION,
            )

        entry: dict[str, Any] = {
            "id": wiki_id,
            "name": name.strip(),
            "base_url": base_url.rstrip("/"),
            "status": "registered",
            "last_indexed": None,
        }

        self._wikis[wiki_id] = entry
        self._save()
        logger.info("Registered wiki: %s (%s)", wiki_id, name)
        return entry

    def get_wiki(self, wiki_id: str) -> dict[str, Any] | None:
        """Retrieve a single wiki entry by ID.

        Args:
            wiki_id: The wiki slug to look up.

        Returns:
            The wiki entry dict, or ``None`` if not found.
        """
        return self._wikis.get(wiki_id)

    def list_wikis(self) -> list[dict[str, Any]]:
        """Return all registered wiki entries.

        Returns:
            A list of wiki entry dicts.
        """
        return list(self._wikis.values())

    def update_status(self, wiki_id: str, status: str, last_indexed: datetime | None = None) -> dict[str, Any]:
        """Update the status of a registered wiki.

        Args:
            wiki_id: The wiki slug to update.
            status: New status.  Must be one of ``VALID_STATUSES``.
            last_indexed: Optional timestamp.  If ``None`` and status is
                ``"indexed"``, the current UTC time is used.

        Returns:
            The updated wiki entry dict.

        Raises:
            WikiRagError: If the wiki is not registered or the status is invalid.
        """
        if wiki_id not in self._wikis:
            raise WikiRagError(
                f"Wiki '{wiki_id}' is not registered.",
                category=ErrorCategory.VALIDATION,
            )

        if status not in VALID_STATUSES:
            raise WikiRagError(
                f"Invalid status '{status}'. Must be one of: {VALID_STATUSES}",
                category=ErrorCategory.VALIDATION,
            )

        self._wikis[wiki_id]["status"] = status

        if last_indexed is not None:
            self._wikis[wiki_id]["last_indexed"] = last_indexed.isoformat()
        elif status == "indexed":
            self._wikis[wiki_id]["last_indexed"] = datetime.now(UTC).isoformat()

        self._save()
        logger.info("Wiki '%s' status updated to '%s'", wiki_id, status)
        return self._wikis[wiki_id]

    def remove_wiki(self, wiki_id: str) -> dict[str, Any]:
        """Remove a wiki from the registry.

        Args:
            wiki_id: The wiki slug to remove.

        Returns:
            The removed wiki entry dict.

        Raises:
            WikiRagError: If the wiki is not registered.
        """
        if wiki_id not in self._wikis:
            raise WikiRagError(
                f"Wiki '{wiki_id}' is not registered.",
                category=ErrorCategory.VALIDATION,
            )

        removed = self._wikis.pop(wiki_id)
        self._save()
        logger.info("Removed wiki: %s", wiki_id)
        return removed
