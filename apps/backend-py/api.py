"""ASGI entry point for the wiki-rag HTTP API.

Run from the repository root::

    python -m uvicorn api:app --app-dir apps/backend-py --host 0.0.0.0 --port 8000

Or from ``apps/backend-py``::

    python api.py
"""

import sys
from pathlib import Path

_BACKEND_ROOT = Path(__file__).resolve().parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from src.api.app import DEFAULT_HOST, DEFAULT_PORT, app  # noqa: E402

__all__ = ["app"]


def main() -> None:
    """Start the Uvicorn server on the documented default port.

    The default bind address is ``0.0.0.0`` and the default port is
    ``8000``.
    """
    import uvicorn

    uvicorn.run("api:app", host=DEFAULT_HOST, port=DEFAULT_PORT, reload=False)


if __name__ == "__main__":
    main()
