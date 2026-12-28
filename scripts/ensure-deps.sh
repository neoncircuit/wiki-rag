#!/usr/bin/env bash
# Repair missing or broken Python and Node dependencies for local boot.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV_DIR="$ROOT/.venv"
VENV_PYTHON="$VENV_DIR/bin/python"
REQUIREMENTS="$ROOT/apps/backend-py/requirements.txt"
FRONTEND_DIR="$ROOT/apps/frontend-ts"

log() {
    printf '%s\n' "$*"
}

fail() {
    printf 'ERROR: %s\n' "$*" >&2
    exit 1
}

python_env_ok() {
    [[ -x "$VENV_PYTHON" ]] || return 1
    "$VENV_PYTHON" -c "import yaml, click, fastapi, uvicorn" >/dev/null 2>&1
}

node_env_ok() {
    command -v pnpm >/dev/null 2>&1 || return 1
    [[ -x "$ROOT/node_modules/.bin/concurrently" ]] || return 1
    (
        cd "$FRONTEND_DIR"
        pnpm exec node -e "require.resolve('next')"
    ) >/dev/null 2>&1
}

repair_python() {
    log "Python environment is missing or broken; repairing root .venv."
    if [[ ! -f "$REQUIREMENTS" ]]; then
        fail "requirements file not found at $REQUIREMENTS"
    fi
    if ! command -v python3 >/dev/null 2>&1; then
        fail "python3 is required to create .venv"
    fi
    if [[ ! -x "$VENV_PYTHON" ]]; then
        log "Creating virtual environment at $VENV_DIR"
        rm -rf "$VENV_DIR"
        python3 -m venv "$VENV_DIR"
    fi
    "$VENV_PYTHON" -m pip install --upgrade pip
    "$VENV_PYTHON" -m pip install -r "$REQUIREMENTS"
    if ! python_env_ok; then
        fail "Python dependency repair failed; yaml/click/fastapi/uvicorn still cannot be imported"
    fi
    log "Python environment repaired."
}

repair_node() {
    log "Node dependencies are missing or broken; running pnpm install."
    if ! command -v pnpm >/dev/null 2>&1; then
        fail "pnpm is required to install frontend dependencies"
    fi
    if [[ ! -f "$ROOT/package.json" ]]; then
        fail "root package.json is missing"
    fi
    (cd "$ROOT" && pnpm install)
    if ! node_env_ok; then
        fail "Node dependency repair failed; next or concurrently still cannot be resolved"
    fi
    log "Node dependencies repaired."
}

if python_env_ok; then
    log "Python environment is ready."
else
    repair_python
fi

if node_env_ok; then
    log "Node dependencies are ready."
else
    repair_node
fi
