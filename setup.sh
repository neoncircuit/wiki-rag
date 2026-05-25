#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="$PROJECT_ROOT/.venv"
REQUIREMENTS="$PROJECT_ROOT/requirements.txt"

echo "=== wiki-rag Setup ==="

if [ ! -f "$REQUIREMENTS" ]; then
    echo "ERROR: requirements.txt not found at $REQUIREMENTS"
    exit 1
fi

if [ ! -d "$VENV_DIR" ]; then
    echo "Creating virtual environment at $VENV_DIR ..."
    python3 -m venv "$VENV_DIR"
else
    echo "Virtual environment already exists at $VENV_DIR"
fi

echo "Activating virtual environment ..."
source "$VENV_DIR/bin/activate"

echo "Installing / upgrading dependencies ..."
pip install --upgrade pip
pip install -r "$REQUIREMENTS"

echo "Creating data directories ..."
mkdir -p "$PROJECT_ROOT/data/cache" "$PROJECT_ROOT/data/chroma" "$PROJECT_ROOT/data/logs" "$PROJECT_ROOT/data/bm25" "$PROJECT_ROOT/data/feedback" "$PROJECT_ROOT/data/eval" "$PROJECT_ROOT/data/eval/results"

if [ ! -f "$PROJECT_ROOT/.env" ] && [ -f "$PROJECT_ROOT/.env.example" ]; then
    cp "$PROJECT_ROOT/.env.example" "$PROJECT_ROOT/.env"
    echo "Created .env from .env.example -- review and fill in API keys."
fi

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
