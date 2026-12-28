#!/usr/bin/env bash
# Start the FastAPI backend and Next.js frontend, repairing deps if needed.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENSURE="$ROOT/scripts/ensure-deps.sh"
PREFERRED_FRONTEND_PORT=3000
PREFERRED_BACKEND_PORT=8000
PORT_SCAN_LIMIT=20
FRONTEND_PORT=""
BACKEND_PORT=""
DEV_PID=""

log() {
    printf '%s\n' "$*"
}

fail() {
    printf 'ERROR: %s\n' "$*" >&2
    exit 1
}

port_is_free() {
    local port="$1"
    python3 - "$port" <<'PY'
import socket
import sys

port = int(sys.argv[1])
for host in ("127.0.0.1", "0.0.0.0"):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind((host, port))
    except OSError:
        sys.exit(1)
    finally:
        sock.close()
sys.exit(0)
PY
}

find_free_port() {
    local start="$1"
    local limit="$2"
    local port
    local last=$((start + limit - 1))
    for ((port = start; port <= last; port++)); do
        if port_is_free "$port"; then
            printf '%s\n' "$port"
            return 0
        fi
    done
    return 1
}

select_ports() {
    FRONTEND_PORT="$(find_free_port "$PREFERRED_FRONTEND_PORT" "$PORT_SCAN_LIMIT")" \
        || fail "no free frontend port in ${PREFERRED_FRONTEND_PORT}-$((PREFERRED_FRONTEND_PORT + PORT_SCAN_LIMIT - 1))"
    BACKEND_PORT="$(find_free_port "$PREFERRED_BACKEND_PORT" "$PORT_SCAN_LIMIT")" \
        || fail "no free backend port in ${PREFERRED_BACKEND_PORT}-$((PREFERRED_BACKEND_PORT + PORT_SCAN_LIMIT - 1))"

    if [[ "$FRONTEND_PORT" != "$PREFERRED_FRONTEND_PORT" ]]; then
        log "Frontend port ${PREFERRED_FRONTEND_PORT} is busy; using ${FRONTEND_PORT}."
    fi
    if [[ "$BACKEND_PORT" != "$PREFERRED_BACKEND_PORT" ]]; then
        log "Backend port ${PREFERRED_BACKEND_PORT} is busy; using ${BACKEND_PORT}."
    fi

    export NEXT_PUBLIC_API_BASE_URL="http://localhost:${BACKEND_PORT}"
    export FRONTEND_ORIGIN="http://localhost:${FRONTEND_PORT}"
    log "Backend URL:  http://localhost:${BACKEND_PORT}"
    log "Frontend URL: http://localhost:${FRONTEND_PORT}"
    log "API base URL: ${NEXT_PUBLIC_API_BASE_URL}"
}

cleanup() {
    if [[ -n "${DEV_PID}" ]] && kill -0 "$DEV_PID" >/dev/null 2>&1; then
        kill "$DEV_PID" >/dev/null 2>&1 || true
        wait "$DEV_PID" >/dev/null 2>&1 || true
    fi
}

run_servers() {
    local concurrently_bin="$ROOT/node_modules/.bin/concurrently"
    local backend_cmd frontend_cmd
    [[ -x "$concurrently_bin" ]] || fail "concurrently is not installed; run pnpm install"

    backend_cmd="$ROOT/.venv/bin/python -m uvicorn api:app --app-dir $ROOT/apps/backend-py --host 0.0.0.0 --port ${BACKEND_PORT}"
    frontend_cmd="pnpm --dir $ROOT/apps/frontend-ts exec next dev --port ${FRONTEND_PORT}"

    "$concurrently_bin" \
        --kill-others \
        --kill-others-on-fail \
        --names backend,frontend \
        --prefix-colors blue,green \
        "$backend_cmd" \
        "$frontend_cmd" &
    DEV_PID=$!
    wait "$DEV_PID"
}

start_with_retry() {
    local status=0
    select_ports
    set +e
    run_servers
    status=$?
    set -e
    DEV_PID=""

    if [[ "$status" -eq 0 || "$status" -eq 130 || "$status" -eq 143 ]]; then
        return "$status"
    fi

    log "Dev start failed with exit ${status}; repairing dependencies and retrying once."
    bash "$ENSURE"
    select_ports
    set +e
    run_servers
    status=$?
    set -e
    DEV_PID=""
    return "$status"
}

trap cleanup EXIT INT TERM

bash "$ENSURE"
start_with_retry
exit $?
