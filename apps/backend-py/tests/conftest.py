"""Pytest configuration for the backend test suite.

Ensures ``src`` is importable when tests are launched from the
repository root or from ``apps/backend-py``.
"""

import sys
from pathlib import Path

_BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))
