"""Unit tests for WikiRegistry CRUD operations."""

import os
import tempfile
from pathlib import Path

import pytest
import yaml

from src.handlers.error_handler import WikiRagError, ErrorCategory
from src.registry.registry import WikiRegistry, VALID_STATUSES


@pytest.fixture
def temp_dir(tmp_path):
    """Provide a temporary directory for test files."""
    return tmp_path


@pytest.fixture
def registry(temp_dir):
    """Create a WikiRegistry with a temporary YAML file."""
    registry_path = temp_dir / "test_registry.yaml"
    return WikiRegistry(registry_path=registry_path)


@pytest.fixture
def preloaded_registry(temp_dir):
    """Create a WikiRegistry preloaded with test data."""
    registry_path = temp_dir / "test_registry.yaml"
    initial = {
        "runescape": {
            "id": "runescape",
            "name": "RuneScape Wiki",
            "base_url": "https://runescape.wiki",
            "status": "indexed",
            "last_indexed": "2026-04-01T00:00:00+00:00",
        },
        "minecraft": {
            "id": "minecraft",
            "name": "Minecraft Wiki",
            "base_url": "https://minecraft.wiki",
            "status": "registered",
            "last_indexed": None,
        },
    }
    registry_path.write_text(yaml.dump(initial), encoding="utf-8")
    return WikiRegistry(registry_path=registry_path)


class TestWikiRegistration:
    """Tests for the register operation."""

    def test_register_basic(self, registry):
        """Register a wiki with valid parameters."""
        entry = registry.register("test-wiki", "Test Wiki", "https://test.wiki")
        assert entry["id"] == "test-wiki"
        assert entry["name"] == "Test Wiki"
        assert entry["base_url"] == "https://test.wiki"
        assert entry["status"] == "registered"
        assert entry["last_indexed"] is None

    def test_register_persists(self, registry):
        """Registry state is persisted to the YAML file."""
        registry.register("test-wiki", "Test Wiki", "https://test.wiki")
        reloaded = WikiRegistry(registry_path=registry._registry_path)
        assert reloaded.get_wiki("test-wiki") is not None

    def test_register_normalises_id(self, registry):
        """Wiki ID is lowercased and stripped of whitespace."""
        entry = registry.register("  My-Wiki  ", "My Wiki", "https://test.wiki")
        assert entry["id"] == "my-wiki"

    def test_register_strips_base_url(self, registry):
        """Trailing slash is removed from base_url."""
        entry = registry.register("test", "Test", "https://test.wiki/")
        assert entry["base_url"] == "https://test.wiki"

    def test_register_duplicate_raises(self, registry):
        """Registering the same wiki ID twice raises an error."""
        registry.register("test", "Test", "https://test.wiki")
        with pytest.raises(WikiRagError) as exc_info:
            registry.register("test", "Test", "https://other.wiki")
        assert exc_info.value.category == ErrorCategory.VALIDATION

    def test_register_invalid_id_empty(self, registry):
        """Empty wiki ID raises a validation error."""
        with pytest.raises(WikiRagError):
            registry.register("", "Test", "https://test.wiki")

    def test_register_invalid_id_too_long(self, registry):
        """Wiki ID exceeding 50 characters raises a validation error."""
        long_id = "a" * 51
        with pytest.raises(WikiRagError):
            registry.register(long_id, "Test", "https://test.wiki")

    def test_register_invalid_id_special_chars(self, registry):
        """Wiki ID with uppercase letters or special chars raises."""
        with pytest.raises(WikiRagError):
            registry.register("My Wiki", "Test", "https://test.wiki")
        with pytest.raises(WikiRagError):
            registry.register("my_wiki!", "Test", "https://test.wiki")

    def test_register_valid_id_with_hyphens(self, registry):
        """Wiki ID with hyphens is accepted."""
        entry = registry.register("my-wiki-123", "Test", "https://test.wiki")
        assert entry["id"] == "my-wiki-123"

    def test_register_valid_id_single_char(self, registry):
        """Single character wiki ID is accepted."""
        entry = registry.register("a", "Test", "https://test.wiki")
        assert entry["id"] == "a"

    def test_register_invalid_url_no_protocol(self, registry):
        """URL without http/https raises a validation error."""
        with pytest.raises(WikiRagError):
            registry.register("test", "Test", "test.wiki")

    def test_register_invalid_url_no_domain(self, registry):
        """URL without a domain raises a validation error."""
        with pytest.raises(WikiRagError):
            registry.register("test", "Test", "https://")


class TestWikiRetrieval:
    """Tests for get_wiki and list_wikis."""

    def test_get_wiki_exists(self, preloaded_registry):
        """Retrieve a wiki that exists."""
        wiki = preloaded_registry.get_wiki("runescape")
        assert wiki is not None
        assert wiki["name"] == "RuneScape Wiki"

    def test_get_wiki_not_exists(self, preloaded_registry):
        """Retrieve a wiki that does not exist returns None."""
        wiki = preloaded_registry.get_wiki("nonexistent")
        assert wiki is None

    def test_list_wikis_all(self, preloaded_registry):
        """List all registered wikis."""
        wikis = preloaded_registry.list_wikis()
        assert len(wikis) == 2
        ids = {w["id"] for w in wikis}
        assert ids == {"runescape", "minecraft"}

    def test_list_wikis_empty(self, registry):
        """List wikis on an empty registry returns empty list."""
        assert registry.list_wikis() == []

    def test_list_wikis_returns_copies(self, preloaded_registry):
        """list_wikis returns copies, not references to internal state."""
        wikis = preloaded_registry.list_wikis()
        wikis[0]["name"] = "MODIFIED"
        assert preloaded_registry.get_wiki("runescape")["name"] == "RuneScape Wiki"


class TestWikiStatusUpdate:
    """Tests for update_status."""

    def test_update_status_registered(self, preloaded_registry):
        """Update status to registered."""
        wiki = preloaded_registry.update_status("runescape", "registered")
        assert wiki["status"] == "registered"

    def test_update_status_indexed_sets_timestamp(self, preloaded_registry):
        """Updating to 'indexed' auto-sets last_indexed."""
        wiki = preloaded_registry.update_status("minecraft", "indexed")
        assert wiki["status"] == "indexed"
        assert wiki["last_indexed"] is not None

    def test_update_status_custom_timestamp(self, preloaded_registry):
        """Explicit timestamp is respected when provided."""
        from datetime import datetime, timezone
        ts = datetime(2025, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        wiki = preloaded_registry.update_status("minecraft", "indexed", last_indexed=ts)
        assert wiki["last_indexed"] == "2025-01-01T12:00:00+00:00"

    def test_update_status_invalid_status(self, preloaded_registry):
        """Invalid status string raises a validation error."""
        with pytest.raises(WikiRagError):
            preloaded_registry.update_status("runescape", "unknown_status")

    def test_update_status_nonexistent_wiki(self, preloaded_registry):
        """Updating status of unregistered wiki raises an error."""
        with pytest.raises(WikiRagError):
            preloaded_registry.update_status("nonexistent", "indexed")

    def test_update_status_persists(self, preloaded_registry):
        """Status update is persisted to disk."""
        preloaded_registry.update_status("minecraft", "indexed")
        reloaded = WikiRegistry(registry_path=preloaded_registry._registry_path)
        assert reloaded.get_wiki("minecraft")["status"] == "indexed"


class TestWikiRemoval:
    """Tests for remove_wiki."""

    def test_remove_existing(self, preloaded_registry):
        """Remove an existing wiki returns its entry."""
        removed = preloaded_registry.remove_wiki("runescape")
        assert removed["id"] == "runescape"
        assert preloaded_registry.get_wiki("runescape") is None

    def test_remove_persists(self, preloaded_registry):
        """Removal is persisted to disk."""
        preloaded_registry.remove_wiki("runescape")
        reloaded = WikiRegistry(registry_path=preloaded_registry._registry_path)
        assert reloaded.get_wiki("runescape") is None

    def test_remove_nonexistent_raises(self, preloaded_registry):
        """Removing a wiki that does not exist raises an error."""
        with pytest.raises(WikiRagError):
            preloaded_registry.remove_wiki("nonexistent")

    def test_remove_decrements_count(self, preloaded_registry):
        """After removal, list_wikis count decreases."""
        assert len(preloaded_registry.list_wikis()) == 2
        preloaded_registry.remove_wiki("runescape")
        assert len(preloaded_registry.list_wikis()) == 1


class TestRegistryPersistence:
    """Tests for YAML persistence and directory creation."""

    def test_creates_directory_on_init(self, temp_dir):
        """Registry creates its parent directory if it does not exist."""
        nested_path = temp_dir / "deep" / "nested" / "registry.yaml"
        WikiRegistry(registry_path=nested_path)
        assert nested_path.parent.exists()

    def test_empty_registry_file_created(self, temp_dir):
        """A fresh registry creates an empty YAML file."""
        registry_path = temp_dir / "fresh.yaml"
        WikiRegistry(registry_path=registry_path)
        assert registry_path.exists()
        data = yaml.safe_load(registry_path.read_text(encoding="utf-8"))
        assert data is None or data == {}

    def test_data_format(self, preloaded_registry):
        """Persisted data is valid YAML with expected keys."""
        wiki = preloaded_registry.get_wiki("runescape")
        assert "id" in wiki
        assert "name" in wiki
        assert "base_url" in wiki
        assert "status" in wiki
        assert "last_indexed" in wiki
