# AGENTS.md — rules for coding agents

Read `docs/architecture.md` and `docs/configuration.md` before any task. Work from `tasks/current_sprint.md` top to bottom; tick boxes as you finish. If the sprint is `IDLE`, ask — never pull from the backlog.

## Hard rules

### Invariants — project-specific, authored fresh, never generated
1. Each wiki stays isolated by wiki_id in registry, Chroma collections, and BM25 files.
2. Query answers are grounded in retrieved wiki context, or the system says the context is insufficient.
3. Missing config or secrets fail closed; the app does not invent credentials.
4. Query, ingest, and eval paths emit structured logs.
5. Retrieval and pipeline changes keep unit tests that do not need network or a real LLM.
6. Identity of a wiki comes from the registry slug, never from an untrusted request body alone.
7. The Next.js app talks to the Python HTTP API only. It does not import Chroma, Ollama, or src/ modules.
8. Generated Next.js / lockfile artifacts are regenerated, not hand-edited.

### Process — copy verbatim across projects
9.  Type hints + docstrings (Python); strict mode + JSDoc on exports (TS). No `Any`/`any` without a why-comment.
10. Tests never need network or a real LLM. Use fakes.
11. No new dependencies beyond Allowed dependencies without justification in handoff.md.
12. Not covered by the docs? Don't guess. Most conservative option, `TODO(question): …` marker, log the question in `docs/architecture.md`.
13. One task per TODO item. Files under ~200 lines (generated files exempt).
14. The human commits. An agent commits only when the human invokes `/commit` after a reviewer `PASS`.
15. Never read, print, or commit `.env` or real secrets. `.env.example` only.
16. Layout, Commands and Env are updated in the same diff that changes them.
17. Permanent lessons go to `docs/`, never left in task notes.
18. Full dashboard console (register/index/chat/eval UI) stays out of scope until a later sprint. Query-quality work requested by the user, including retrieval-mode defaults, rewrite, and prompt-template changes, is in scope.

## Roles (tool-agnostic)

Pipeline: **planner → coder → reviewer → human commits**. Any tool may fill any role; the files are the interface. One session holds one role at a time — state it at the top of your first message.

| Role | Does | Writes | Never |
|---|---|---|---|
| Planner | Picks next item; approach, steps, files in scope, checkable acceptance criteria | `tasks/active/{slug}/task.md` | Writes code |
| Coder | Implements task.md exactly; records what changed and how to verify | `notes.md`, `handoff.md`, code + tests | Commits, or changes scope (→ stop, note in handoff.md, return to planner) |
| Reviewer | Checks diff against criteria and every handoff claim; runs `make lint`, `make test`, and frontend typecheck | findings → `review.md` (persisted by main agent) | Fixes code |
| Human | Reads verdict, commits on PASS, archives folder, ticks TODO | git history | — |

**Verdicts:** `PASS` · `CHANGES REQUESTED` (numbered findings, each tied to a criterion or hard rule number) · `BLOCKED` (needs a decision; question logged in `docs/architecture.md` or `docs/configuration.md`).

**Task folder:** `tasks/active/{slug}/` contains `task.md`, `notes.md`, `handoff.md`, and `review.md`; archived to `tasks/sprints/sprint-NNN/tasks/{slug}/` inside a sprint, else `tasks/done/{slug}/`.

**Rules across roles**
- Acceptance criteria checkable by a command or by reading a specific file — no "works well".
- Reviewer treats handoff.md as claims to verify, not facts. Anything under "not run" is residual risk in the verdict.
- Hard rules apply to every role.

## Allowed dependencies

Runtime Python: the packages already listed in `apps/backend-py/requirements.txt`, plus FastAPI and Uvicorn for the health API.

Frontend: Next.js, React, and TypeScript.

Workspace: root pnpm.

Dev/test: existing test and lint tools already used by the repo (pytest, ruff, and the frontend typechecker).

No other new dependencies without justification in `handoff.md`.

## Layout

Sprint-001 layout.

```text
wiki-rag/
├── apps/backend-py/                 Python RAG pipeline, CLI, tests, config, and health HTTP API
│   ├── main.py                      Click CLI entry point
│   ├── api.py                       FastAPI / Uvicorn entry point
│   ├── requirements.txt             Python runtime, test, and lint dependencies
│   ├── config/                      Model, prompt, logging, demo wiki YAML, and paired and newcomer eval JSONL
│   ├── src/                         Backend packages, including src/api for GET /health
│   └── tests/                       Offline unit tests
├── apps/frontend-ts/                Next.js TypeScript shell; HTTP client of the Python API only
├── data/                            Runtime wiki data at repo root (registry, Chroma, BM25, logs)
├── tasks/                           Sprint scope, active task folders, and scaffolding scripts
├── docs/                            Architecture, configuration, and long-term lessons
├── scripts/ensure-deps.sh           Repairs missing or broken .venv and Node dependencies
├── scripts/dev.sh                   Port scan, then starts backend and frontend together
├── Makefile                         make setup, make dev, make test, make lint, make model-fit
├── package.json                     Root pnpm scripts, including pnpm dev
├── pnpm-workspace.yaml              Workspace membership for apps/frontend-ts
├── pnpm-lock.yaml                   Locked Node dependency graph
├── setup.sh                         Creates or repairs .venv, installs Python and Node dependencies
├── dockerfile                       Backend image that serves the FastAPI health API
├── docker-compose.yaml              Compose service with repo-root data/ mounted at /app/data
├── .env.example                     Documented backend environment variables; copy to .env locally
└── AGENTS.md                        Agent invariants, commands, and layout
```

`apps/backend-py` owns retrieval, ingest, eval, and the health API. `apps/frontend-ts` owns the browser shell. `data/` stays at the repository root so wiki isolation paths do not fork per app.

## Commands (keep working, from repo root)

```bash
make setup
```

Creates or repairs `.venv`, installs Python and Node dependencies, and prepares local runtime directories. Exit 0 on success.

```bash
bash setup.sh
```

Same setup path as `make setup`. Exit 0 on success.

```bash
make dev
```

Repairs missing or broken `.venv` and Node dependencies, then starts the Python health API and the Next.js shell. Preferred ports are 8000 (backend) and 3000 (frontend). If a preferred port is busy, boot scans the next 20 ports and prints the chosen URLs. The frontend receives `NEXT_PUBLIC_API_BASE_URL` for the selected backend port.

```bash
pnpm dev
```

Same developer boot as `make dev`, including dependency repair and port scan.

```bash
make test
```

Runs the offline unit tests from `apps/backend-py`. Exit 0 when the suite passes. Tests must not need network or a real LLM.

```bash
make lint
```

Runs backend ruff and frontend ESLint. Exit 0 when lint is clean.

```bash
make model-fit
```

Optional hardware-suitability check. Requires the host `llmfit` binary on `PATH`. Prints the llmfit fit table for this machine. Exit 0 on success. This command does not measure RAG answer quality.

```bash
pnpm --filter frontend-ts typecheck
```

Runs the frontend TypeScript checker. Exit 0 when types are clean.

```bash
python apps/backend-py/main.py
```

CLI entry point for wiki register, list, index, query, eval, analyze-quality, model-fit, and remove.

```bash
python -m uvicorn api:app --app-dir apps/backend-py --host 0.0.0.0 --port 8000
```

Starts the FastAPI health API without the frontend.

```bash
docker compose up --build
```

Builds the backend image and serves `GET /health` on port 8000. Repo-root `data/` is mounted at `/app/data`.

```bash
docker compose run --rm wiki-rag python apps/backend-py/main.py list
```

Runs the Click CLI inside the backend image.

Reviewer verification: `make lint`, `make test`, and `pnpm --filter frontend-ts typecheck`. Each command exits 0 on success.

Health check after boot: request `GET /health` on the backend URL printed by `make dev` (preferred `http://localhost:8000/health`). Frontend shell: the frontend URL printed by `make dev` (preferred `http://localhost:3000`).

## Env (`.env.example`)

Copy `.env.example` to `.env` locally. Do not commit `.env`. Missing required secrets fail closed. Frontend public config lives in `apps/frontend-ts/.env.example`.

| Variable | Default | Notes |
|---|---|---|
| `LLM_PROVIDER` | `ollama` | `ollama` or `claude` |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Local Ollama URL |
| `OLLAMA_LLM_MODEL` | `mistral` | Default Ollama chat model |
| `OLLAMA_EMBEDDING_MODEL` | `nomic-embed-text` | Default Ollama embedding model |
| `ANTHROPIC_API_KEY` | empty | Required only when `LLM_PROVIDER=claude`. Empty is valid for the default Ollama path. |
| `CHROMA_PERSIST_DIR` | `data/chroma` | Vector store directory at repo root |
| `API_REQUEST_TIMEOUT` | `30` | MediaWiki HTTP timeout in seconds |
| `API_RATE_LIMIT_REQUESTS_PER_SECOND` | `2` | Per-host MediaWiki rate limit |
| `API_MAX_RETRIES` | `3` | MediaWiki retry count |
| `API_RETRY_BACKOFF_FACTOR` | `1.0` | Exponential backoff base delay in seconds |
| `LOG_LEVEL` | `INFO` | Root log level |
| `NEXT_PUBLIC_API_BASE_URL` | `http://localhost:8000` | Frontend origin of the Python API. `make dev` sets this to the scanned backend port. Documented in `apps/frontend-ts/.env.example`. |
| `FRONTEND_ORIGIN` | `http://localhost:3000` | Optional CORS origin for the Next.js shell. `make dev` sets this to the scanned frontend port. |

There is no fake-LLM flag in `.env.example`. Tests use fakes in code, not a live provider.
