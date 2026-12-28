# Task: Move backend to apps/backend-py

**Sprint:** `sprint-001`
**Created:** 2026-12-27

## Goal

The Python RAG pipeline, CLI, config, and tests live under `apps/backend-py`, and a FastAPI health endpoint is reachable on port 8000 without changing retrieval behaviour.

## Constraints & Context

- Preserve wiki isolation by `wiki_id` in the registry, Chroma collections, and BM25 files.
- Do not change query quality, retrieval defaults, or prompt templates.
- Do not build the full dashboard console.
- Tests stay offline and must not need a network or a real LLM.
- `data/` stays at the repository root.
- Allowed new runtime dependencies for this task: FastAPI and Uvicorn for the health API.
- The Next.js app, when present, talks to this HTTP API only.
- Missing config or secrets fail closed; the app does not invent credentials.
- Other sprint tasks own the frontend, resilient boot, CI, docs, and Docker updates.

## Acceptance Criteria

- [ ] `apps/backend-py/main.py` exists and `python apps/backend-py/main.py --help` exits 0.
- [ ] Backend modules, config, and tests that previously lived at `src/`, `config/`, `tests/`, and root `main.py` are reachable from `apps/backend-py` (moved or equivalently relocated). Root copies are not required after the move if the CLI path above works.
- [ ] A health HTTP API listens on port 8000. `GET` against the health route returns a successful JSON or text status without requiring Ollama, Chroma queries, or wiki data.
- [ ] `requirements.txt` (root or `apps/backend-py`) lists FastAPI and Uvicorn in addition to the existing Python runtime dependencies.
- [ ] Existing unit tests still run offline. The backend test command used by the repo exits 0, or the handoff records the exact command and result if the root test entry point is owned by another task.
- [ ] No retrieval default, prompt template, or query-quality behaviour is changed as part of the move. Diff review of `config/` prompt and retrieval sections shows no intentional behaviour change.

## Plan

1. Create `apps/backend-py` and relocate the Python CLI, packages, config, and tests without changing retrieval or prompt behaviour.
2. Keep `data/` at the repository root and update path resolution so registry, Chroma, BM25, and logs still land there.
3. Add a FastAPI health route served by Uvicorn on port 8000.
4. Add FastAPI and Uvicorn to the Python dependency list.
5. Run the offline unit tests and record the health check in `handoff.md`.

## Status

`todo`

## Outcome

Fill in when the task closes. What actually happened, and what would a future
reader need to know? This is the raw material for the sprint retrospective.
