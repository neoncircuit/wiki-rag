"""Project-wide structured logger configuration.

Sets up logging from config/logging_config.yaml. Falls back to a basic
console handler if the config file is missing or malformed.
"""

import logging
import logging.config
from pathlib import Path
from typing import Optional

import yaml

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
_LOG_CONFIG_PATH = _PROJECT_ROOT / "config" / "logging_config.yaml"


def setup_logging(config_path: Optional[Path] = None) -> None:
    """Configure the root logger using a YAML config file.

    Args:
        config_path: Path to a logging YAML config file. Defaults to
            ``config/logging_config.yaml`` relative to the project root.
            If the file cannot be read, a basic console logger is configured.
    """
    config_path = config_path or _LOG_CONFIG_PATH

    if config_path.exists():
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                config = yaml.safe_load(f)
            logging.config.dictConfig(config)
            return
        except (yaml.YAMLError, ValueError, TypeError) as exc:
            basic_setup()
            logging.getLogger(__name__).warning(
                "Failed to load logging config from %s: %s. Using basic config.",
                config_path,
                exc,
            )
            return

    basic_setup()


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
