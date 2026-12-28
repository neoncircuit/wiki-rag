"""Unit tests for the FastAPI health stub."""

import pytest
from fastapi.testclient import TestClient

from src.api.app import FRONTEND_ORIGIN, allowed_frontend_origins, app


def test_health_returns_ok() -> None:
    """GET /health returns JSON with status ok."""
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_allows_frontend_cors() -> None:
    """GET /health includes CORS headers for the Next.js origin."""
    client = TestClient(app)
    response = client.get("/health", headers={"Origin": FRONTEND_ORIGIN})
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == FRONTEND_ORIGIN


def test_allowed_frontend_origins_includes_boot_origin(monkeypatch: pytest.MonkeyPatch) -> None:
    """Boot may pass a fallback frontend origin through FRONTEND_ORIGIN."""
    monkeypatch.setenv("FRONTEND_ORIGIN", "http://localhost:3001")
    origins = allowed_frontend_origins()
    assert FRONTEND_ORIGIN in origins
    assert "http://localhost:3001" in origins
    assert "http://127.0.0.1:3001" in origins
