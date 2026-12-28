# Handoff

Written by the coder when implementation stops. The reviewer treats everything here
as a claim to verify, not as fact.

## What changed

| File | Change |
| --- | --- |
| `.github/workflows/ci.yml` | Backend lint/test from `apps/backend-py`; frontend install, lint, and typecheck; cache key hashes `apps/backend-py/requirements.txt`; Docker health check; added `master` triggers because the current branch is `master`. |
| `dockerfile` | Installs `apps/backend-py/requirements.txt`, copies the backend tree, serves FastAPI on port 8000. |
| `docker-compose.yaml` | Publishes 8000, mounts repo-root `data/` at `/app/data`, sets `FRONTEND_ORIGIN`. |
| `.dockerignore` | Excludes `.venv`, Node artifacts, `data/`, frontend sources, and secrets from the build context. |
| `README.md` | Monorepo structure, `make setup` / `make dev` / `pnpm dev`, port scan, health URL, CLI paths, mermaid boot flow. |
| `docs/architecture.md` | Monorepo boot/query-shell mermaid; CLI and module paths updated. |
| `docs/configuration.md` | Config paths under `apps/backend-py/config/`; documents `NEXT_PUBLIC_API_BASE_URL` and `FRONTEND_ORIGIN`. |
| `docs/api-reference.md` | Adds `GET /health`; CLI examples use `python apps/backend-py/main.py`. |
| `docs/ingestion.md` | Module paths updated to `apps/backend-py/src/`. |
| `AGENTS.md` | Layout, commands, env, and reviewer checks match the monorepo, including port scan. |
| `.gitignore` | Ignores `.next/`, `out/`, `*.tsbuildinfo`, and pnpm debug logs. `node_modules/` was already ignored. |
| `apps/frontend-ts/AGENTS.md` | Replaced generated Next.js boilerplate with a pointer to root `AGENTS.md`. |
| `apps/backend-py/scripts/check.py` | Usage path updated to `apps/backend-py/scripts/check.py`. |

## How to verify

Commands run, with their actual results.

```text
make test
# pass, 308 passed, 1 skipped, exit 0

make lint
# pass, ruff check and format clean, frontend eslint exit 0

pnpm --filter frontend-ts typecheck
# pass, tsc --noEmit, exit 0

docker compose build
# pass, image wiki-rag-wiki-rag built, exit 0

docker compose up -d && curl -sf http://127.0.0.1:8000/health
# pass, {"status":"ok"}

docker compose exec wiki-rag python -c "from src.utils.paths import REPO_ROOT, DATA_DIR; print(REPO_ROOT); print(DATA_DIR)"
# /app
# /app/data

docker compose run --rm --no-deps wiki-rag python apps/backend-py/main.py --help
# pass, Click CLI help printed, exit 0
```

Grep of `README.md`, `docs/`, and `AGENTS.md` found no leftover `python main.py` commands.

## Acceptance criteria

- [x] `README.md` tells a developer to clone the repo and run `make setup` then `make dev` or `pnpm dev`, and names ports 8000 (backend health) and 3000 (frontend). — README Getting Started.
- [x] `docs/architecture.md` and `docs/configuration.md` describe `apps/backend-py`, `apps/frontend-ts`, and `data/` at the repository root. CLI examples use `python apps/backend-py/main.py`. — both files updated.
- [x] CI runs backend lint and tests against the relocated Python tree and runs frontend typecheck. The workflow file references the new paths, not only root `src/` and `tests/`. — `.github/workflows/ci.yml`.
- [x] Docker build context and compose services match the sprint-001 layout and can start the backend health API. — `docker compose build` and `GET /health` returned `{"status":"ok"}`.
- [x] `make lint`, `make test`, and the frontend typecheck command are documented and are the commands a reviewer runs. — README Developer Checks and `AGENTS.md` Commands.
- [x] `.env.example` remains the documented source of environment variables. No secret values are added to docs or CI. — configuration docs point at `.env.example`; CI does not inject secrets.

## Not run

- GitHub Actions itself was not executed on GitHub. Local equivalents of lint, test, typecheck, and Docker build were run.
- Frontend container image was not added. Compose starts the backend health API only.

## Deviations from task.md

- Added `master` to CI push, pull request, and Docker build conditions because the current branch is `master` and the previous workflow would never run on it. `main` and `develop` remain.
- Added `.dockerignore` so the backend image does not copy `.venv`, Node artifacts, or local `data/`.

## Open questions

- None
