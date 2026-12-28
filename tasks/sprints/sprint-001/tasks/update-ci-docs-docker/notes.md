# Scratchpad & Notes

Disposable working memory for this task. Anything permanent belongs in
`task.md`, `docs/`, or the sprint retrospective — not here.

## Observations

- Current git branch is `master`. CI previously triggered only `main` and `develop`, so `master` was added to push, pull request, and the Docker build condition.
- Backend path helper resolves `data/` from repository root. The Docker image therefore keeps `apps/backend-py` under `/app` so `REPO_ROOT` is `/app` and the compose volume `./data:/app/data` is correct.
- `apps/frontend-ts/AGENTS.md` was generated Next.js boilerplate. It now points at the root `AGENTS.md`. `next.config.ts` already sets `agentRules: false`.
- Compose still requires a local `.env` via `env_file`. That file was not read.

## Attempted Approaches

- Default Docker process is the FastAPI health API. The Click CLI remains available by overriding the container command.
- Frontend was left out of Compose. Local `make dev` / `pnpm dev` still starts both apps.

## Blockers / Questions

- None

## References

- CI: `.github/workflows/ci.yml`
- Docker: `dockerfile`, `docker-compose.yaml`, `.dockerignore`
- Boot: `scripts/dev.sh` port scan of 20 ports from 8000 and 3000
