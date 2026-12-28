"""Filesystem roots for the backend app and the repository.

The Python backend lives in ``apps/backend-py``. Runtime data stays at
the repository root so existing indexes keep working regardless of the
current working directory.
"""

from pathlib import Path

# paths.py -> utils -> src -> apps/backend-py
BACKEND_ROOT: Path = Path(__file__).resolve().parent.parent.parent
# apps/backend-py -> apps -> repository root
REPO_ROOT: Path = BACKEND_ROOT.parent.parent
CONFIG_DIR: Path = BACKEND_ROOT / "config"
DATA_DIR: Path = REPO_ROOT / "data"
ENV_FILE: Path = REPO_ROOT / ".env"


def backend_root() -> Path:
    """Return the backend application root (``apps/backend-py``).

    Returns:
        Absolute path to the backend app root.
    """
    return BACKEND_ROOT


def repo_root() -> Path:
    """Return the repository root.

    Returns:
        Absolute path to the repository root.
    """
    return REPO_ROOT


def config_path(*parts: str) -> Path:
    """Join path segments under the backend config directory.

    Args:
        *parts: Path segments relative to ``apps/backend-py/config``.

    Returns:
        Absolute path under the backend config directory.
    """
    return CONFIG_DIR.joinpath(*parts)


def data_path(*parts: str) -> Path:
    """Join path segments under the repository-root data directory.

    Args:
        *parts: Path segments relative to ``<repo>/data``.

    Returns:
        Absolute path under the repository data directory.
    """
    return DATA_DIR.joinpath(*parts)


def resolve_repo_path(path: str | Path) -> Path:
    """Resolve a path against the repository root when it is relative.

    Absolute paths are returned unchanged. Relative paths such as
    ``data/chroma`` are resolved from the repository root so CLI and
    tests work from either the repo root or ``apps/backend-py``.

    Args:
        path: Absolute or repository-relative filesystem path.

    Returns:
        Absolute resolved path.
    """
    candidate = Path(path)
    if candidate.is_absolute():
        return candidate
    return (REPO_ROOT / candidate).resolve()


def env_file() -> Path:
    """Return the repository-root ``.env`` path.

    Returns:
        Absolute path to ``<repo>/.env``. The file may or may not exist.
    """
    return ENV_FILE
