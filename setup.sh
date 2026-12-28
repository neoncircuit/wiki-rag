#!/usr/bin/env bash
set -euo pipefail

# Backend sources live in apps/backend-py; the virtualenv stays at the repo root.
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="$PROJECT_ROOT/.venv"
VENV_PYTHON="$VENV_DIR/bin/python"
REQUIREMENTS="$PROJECT_ROOT/apps/backend-py/requirements.txt"

echo "=== wiki-rag Setup ==="

if [ ! -f "$REQUIREMENTS" ]; then
    echo "ERROR: requirements.txt not found at $REQUIREMENTS"
    exit 1
fi

if [ ! -x "$VENV_PYTHON" ]; then
    echo "Creating virtual environment at $VENV_DIR ..."
    rm -rf "$VENV_DIR"
    python3 -m venv "$VENV_DIR"
else
    echo "Virtual environment already exists at $VENV_DIR"
fi

echo "Installing / upgrading dependencies ..."
"$VENV_PYTHON" -m pip install --upgrade pip
"$VENV_PYTHON" -m pip install -r "$REQUIREMENTS"

if ! "$VENV_PYTHON" -c "import yaml, click, fastapi, uvicorn" >/dev/null 2>&1; then
    echo "ERROR: Python dependencies are still incomplete after install."
    exit 1
fi

echo "Creating data directories ..."
mkdir -p "$PROJECT_ROOT/data/cache" "$PROJECT_ROOT/data/chroma" "$PROJECT_ROOT/data/logs" "$PROJECT_ROOT/data/bm25" "$PROJECT_ROOT/data/feedback" "$PROJECT_ROOT/data/eval" "$PROJECT_ROOT/data/eval/results"

if [ ! -f "$PROJECT_ROOT/.env" ] && [ -f "$PROJECT_ROOT/.env.example" ]; then
    cp "$PROJECT_ROOT/.env.example" "$PROJECT_ROOT/.env"
    echo "Created .env from .env.example -- review and fill in API keys."
fi

if ! command -v pnpm >/dev/null 2>&1; then
    echo "ERROR: pnpm is required to install workspace Node dependencies."
    exit 1
fi

echo "Installing workspace Node dependencies ..."
(cd "$PROJECT_ROOT" && pnpm install)

if command -v direnv &>/dev/null; then
    echo "Setting up direnv for auto-activation ..."
    echo "source .venv/bin/activate" > "$PROJECT_ROOT/.envrc"
    direnv allow "$PROJECT_ROOT"
fi

echo ""
echo "=== Setup Complete ==="
echo ""
echo "The virtual environment will activate automatically when you enter"
echo "the project directory if your shell is configured to use direnv or"
echo "a similar tool. Otherwise, run:"
echo ""
echo "  source .venv/bin/activate"
echo ""
