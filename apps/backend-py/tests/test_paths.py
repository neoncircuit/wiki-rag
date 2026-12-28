"""Unit tests for backend and repository path helpers."""

from pathlib import Path

from src.utils.paths import (
    BACKEND_ROOT,
    REPO_ROOT,
    config_path,
    data_path,
    env_file,
    resolve_repo_path,
)


def test_backend_root_is_apps_backend_py() -> None:
    """Backend root points at apps/backend-py."""
    assert BACKEND_ROOT.name == "backend-py"
    assert BACKEND_ROOT.parent.name == "apps"
    assert (BACKEND_ROOT / "src").is_dir()
    assert (BACKEND_ROOT / "config").is_dir()


def test_repo_root_is_two_levels_above_backend() -> None:
    """Repository root is two levels above the backend app root."""
    assert REPO_ROOT == BACKEND_ROOT.parent.parent
    assert (REPO_ROOT / "apps" / "backend-py").is_dir()


def test_config_and_data_locations() -> None:
    """Config lives in the backend app; runtime data lives at repo root."""
    assert config_path("model_config.yaml") == BACKEND_ROOT / "config" / "model_config.yaml"
    assert data_path("chroma") == REPO_ROOT / "data" / "chroma"
    assert env_file() == REPO_ROOT / ".env"


def test_resolve_repo_path_keeps_absolute_and_anchors_relative() -> None:
    """Relative paths resolve from the repo root; absolute paths stay put."""
    absolute = Path("/tmp/wiki-rag-abs")
    assert resolve_repo_path(absolute) == absolute
    assert resolve_repo_path("data/chroma") == (REPO_ROOT / "data" / "chroma").resolve()
