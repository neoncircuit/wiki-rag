"""CLI query-command registration and retrieval-mode resolution."""

from main import cli, resolve_retrieval_mode


def test_query_command_is_registered() -> None:
    """The Click group exposes the query command."""
    assert "query" in cli.commands


def test_naive_mode_honors_hybrid_config() -> None:
    """Default/naive queries use per-wiki hybrid mode when configured."""
    config = {"retrieval": {"mode": "hybrid"}}
    assert resolve_retrieval_mode("naive", config) == "hybrid"


def test_naive_mode_keeps_vector_when_configured() -> None:
    """Naive queries stay on vector retrieval when that is the config mode."""
    config = {"retrieval": {"mode": "vector"}}
    assert resolve_retrieval_mode("naive", config) == "vector"


def test_hybrid_cli_mode_forces_hybrid() -> None:
    """Explicit hybrid CLI mode ignores a vector config default."""
    config = {"retrieval": {"mode": "vector"}}
    assert resolve_retrieval_mode("hybrid", config) == "hybrid"
