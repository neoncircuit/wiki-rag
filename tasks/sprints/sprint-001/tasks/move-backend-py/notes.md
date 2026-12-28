# Scratchpad & Notes

Disposable working memory for this task. Anything permanent belongs in
`task.md`, `docs/`, or the sprint retrospective — not here.

## Observations

- Backend app root is `apps/backend-py`. Repository root is two levels up.
- Runtime `data/` stays at the repository root so existing indexes keep working.
- Config and prompt templates live in `apps/backend-py/config/`.
- Repo-root `.env` is loaded by the CLI via `src.utils.paths.env_file()`.
- Path resolution is centralized in `apps/backend-py/src/utils/paths.py`.
- Relative runtime paths such as `data/chroma` are resolved against the repo root, so CLI and tests work from either cwd.
- Logging YAML still contains `data/logs/wiki-rag.log`; `setup_logging()` rewrites relative handler filenames to the repo-root path.
- `GET /health` is a FastAPI stub only. Wiki operations remain on the Click CLI.
- Root `.venv` did not exist at the start of this task; it was created to run tests.
- `data/` did not exist at the start of this task. CLI `list` created `data/registry.yaml` at the repo root.

## Attempted Approaches

- Used `git mv` to relocate backend files so history is preserved and root copies are removed.
- Introduced a path helper instead of scattering new `parent` walks.

## Blockers / Questions

- Root CI, Docker, README, `setup.sh`, and Makefile still refer to the old layout. Those files are owned by later tasks.

## References

- Path helper: `apps/backend-py/src/utils/paths.py`
- Health app: `apps/backend-py/src/api/app.py`
- ASGI entry: `apps/backend-py/api.py`
- Test command: `pytest apps/backend-py/tests -c apps/backend-py/pytest.ini -k "not integration"`
