"""Project-wide structured logger configuration.

Sets up logging from config/logging_config.yaml. Falls back to a basic
console handler if the config file is missing or malformed.
"""

import logging
import logging.config
from pathlib import Path
from typing import Any

import yaml

from src.utils.paths import config_path, resolve_repo_path

_LOG_CONFIG_PATH = config_path("logging_config.yaml")


def setup_logging(log_config_path: Path | None = None) -> None:
    """Configure the root logger using a YAML config file.

    Args:
        log_config_path: Path to a logging YAML config file. Defaults to
            ``config/logging_config.yaml`` in the backend app root.
            If the file cannot be read, a basic console logger is configured.
    """
    resolved_config_path = log_config_path or _LOG_CONFIG_PATH

    if resolved_config_path.exists():
        try:
            with open(resolved_config_path, encoding="utf-8") as f:
                config = yaml.safe_load(f)
            logging.config.dictConfig(_resolve_log_filenames(config or {}))
            return
        except (yaml.YAMLError, ValueError, TypeError, OSError) as exc:
            basic_setup()
            logging.getLogger(__name__).warning(
                "Failed to load logging config from %s: %s. Using basic config.",
                resolved_config_path,
                exc,
            )
            return

    basic_setup()


def _resolve_log_filenames(config: dict[str, Any]) -> dict[str, Any]:
    """Rewrite relative log file paths so they land under the repository root.

    Args:
        config: Parsed logging configuration dictionary.

    Returns:
        The same dictionary with handler ``filename`` values resolved.
    """
    handlers = config.get("handlers", {})
    if not isinstance(handlers, dict):
        return config
    for handler in handlers.values():
        if not isinstance(handler, dict):
            continue
        filename = handler.get("filename")
        if not filename:
            continue
        resolved = resolve_repo_path(str(filename))
        resolved.parent.mkdir(parents=True, exist_ok=True)
        handler["filename"] = str(resolved)
    return config


def basic_setup() -> None:
    """Apply a minimal console-only logging configuration as a fallback."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def get_logger(name: str) -> logging.Logger:
    """Return a named logger instance under the ``src`` namespace.

    Args:
        name: Logger name, typically ``__name__`` of the calling module.

    Returns:
        A ``logging.Logger`` instance.
    """
    return logging.getLogger(name)
