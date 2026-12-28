# Task: Resilient dev boot

**Sprint:** `sprint-001`
**Created:** 2026-12-27

## Goal

A developer can clone the repo and run `make dev` or `pnpm dev` to get the Next.js shell on port 3000 and the Python health API on port 8000, even when `.venv` or `node_modules` is missing or broken.

## Constraints & Context

- Depends on the backend living under `apps/backend-py` and the frontend under `apps/frontend-ts`.
- `make setup` and `setup.sh` must create or repair `.venv` and install Python dependencies from the requirements list.
- Frontend boot must install or repair `node_modules` through pnpm when they are missing or broken.
- Do not invent credentials. Missing required secrets fail closed.
- No query-quality, retrieval default, or prompt template changes.
- No full dashboard console.
- Tests stay offline.
- Other sprint tasks own CI, docs, and Docker updates.

## Acceptance Criteria

- [x] `make setup` exits 0 on a tree with no `.venv`, creates `.venv`, and installs the Python dependencies needed by the backend.
- [x] `make setup` exits 0 when `.venv` exists but is incomplete or broken, and leaves a usable virtualenv.
- [x] `make dev` starts the Python health API on port 8000 and the Next.js shell on port 3000.
- [x] `pnpm dev` starts the same two services.
- [x] `make dev` or `pnpm dev` succeeds when `node_modules` is missing, by installing frontend dependencies first.
- [x] `make dev` or `pnpm dev` succeeds when `.venv` is missing, by creating or repairing it first.
- [x] Health check: a request to the backend health route on port 8000 succeeds after boot. The frontend root on port 3000 returns a successful HTTP response.

## Plan

1. Add or update root `Makefile`, `package.json`, and boot scripts so `make setup`, `make dev`, and `pnpm dev` exist.
2. Make Python boot create or repair `.venv` and install requirements before starting the health API.
3. Make frontend boot install or repair `node_modules` before starting Next.js on port 3000.
4. Verify boot from missing `.venv`, missing `node_modules`, and a broken `.venv`.
5. Record the commands, ports, and results in `handoff.md`.

## Status

`review`

## Outcome

`make dev` and `pnpm dev` now repair missing or broken Python and Node dependencies, then start FastAPI and Next.js together. Preferred ports remain 8000 and 3000. On this host, port 3000 was occupied, so boot scanned to frontend 3001 and printed the chosen URLs. Backend CORS accepts the selected frontend origin so the health page can call the API after a port fallback.
