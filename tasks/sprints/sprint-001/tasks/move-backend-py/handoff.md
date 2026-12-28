# Handoff

Written by the coder when implementation stops. The reviewer treats everything here
as a claim to verify, not as fact.

## What changed

| File | Change |
| --- | --- |
| `src/`, `tests/`, `main.py`, `config/`, `requirements.txt`, `pytest.ini`, `ruff.toml`, `setup.py`, `scripts/`, `notebooks/` | Moved from repo root to `apps/backend-py/`. Root copies removed. |
| `apps/backend-py/src/utils/paths.py` | New helper for backend root, repo root, config, data, `.env`, and relative-path resolution. |
| `apps/backend-py/main.py` | Loads repo-root `.env`, backend config, and repo-root eval data paths. Inserts backend root on `sys.path`. |
| `apps/backend-py/src/pipeline/rag_pipeline.py` | Loads prompt templates and model config from backend `config/`. |
| `apps/backend-py/src/indexing/vector_store.py` | Loads backend config; resolves persist directory against repo root. |
| `apps/backend-py/src/ingestion/ingestor.py` | Loads model config from backend `config/`. |
| `apps/backend-py/src/utils/logger.py` | Loads backend logging config; resolves relative log files under repo-root `data/`. |
| `apps/backend-py/src/registry/registry.py` | Default registry path is repo-root `data/registry.yaml`. |
| `apps/backend-py/src/retrieval/bm25_index.py` | Default BM25 directory is repo-root `data/bm25`. |
| `apps/backend-py/src/utils/cache.py` | Default cache directory is repo-root `data/cache`. |
| `apps/backend-py/src/knowledge/knowledge_graph.py` | Default DB path is repo-root `data/knowledge_graph.db`. |
| `apps/backend-py/src/knowledge/feedback_loop.py` | Default feedback file is repo-root `data/feedback/feedback.jsonl`. |
| `apps/backend-py/src/api/app.py` | FastAPI app with `GET /health` and CORS for `http://localhost:3000`. |
| `apps/backend-py/api.py` | ASGI/Uvicorn entry point. Default port 8000. |
| `apps/backend-py/requirements.txt` | Added FastAPI, Uvicorn, httpx, pytest, pytest-cov, and ruff. |
| `apps/backend-py/pytest.ini` | Added `pythonpath = .`. |
| `apps/backend-py/scripts/check.py` | Runs ruff/pytest with cwd set to the backend app root. |
| `apps/backend-py/notebooks/demo.ipynb` | Discovers backend root, puts it on `sys.path`, and reads config from the backend app. |
| `apps/backend-py/tests/conftest.py` | Ensures `src` is importable. |
| `apps/backend-py/tests/test_health.py` | Unit tests for `/health` and CORS. |
| `apps/backend-py/tests/test_paths.py` | Unit tests for the path helper. |
| `apps/backend-py/tests/test_feedback_loop.py` | Default feedback path assertion uses the path helper. |
| `apps/backend-py/tests/test_eval_dataset.py` | Optional eval dataset lookup uses repo-root `data/eval`. |

Config YAML contents, including prompt templates and retrieval defaults, were moved without edits.

## How to verify

Commands run from repo root with `.venv` active unless noted.

```text
python apps/backend-py/main.py --help
# exit 0; lists eval, index, list, register, remove

python apps/backend-py/main.py list
# exit 0; "No wikis registered."
# registry path resolved to <repo>/data/registry.yaml

# from apps/backend-py
python main.py list
# exit 0; "No wikis registered."

pytest apps/backend-py/tests -c apps/backend-py/pytest.ini --tb=short -k "not integration" -q
# 307 passed, 1 skipped in 3.35s
# skip: squid_game_eval.jsonl not available

# from apps/backend-py
pytest tests -k "not integration" -q
# 307 passed, 1 skipped

pytest apps/backend-py/tests/test_health.py apps/backend-py/tests/test_paths.py -c apps/backend-py/pytest.ini -v
# 6 passed

# from apps/backend-py
ruff format --check .
ruff check .
# both passed

# brief live check, then stopped
python -m uvicorn api:app --host 127.0.0.1 --port 8000
curl -sS -D - http://127.0.0.1:8000/health -H "Origin: http://localhost:3000"
# HTTP 200 {"status":"ok"}
# access-control-allow-origin: http://localhost:3000
```

Health server start command for later use, from `apps/backend-py`:

```text
python api.py
# or: python -m uvicorn api:app --host 0.0.0.0 --port 8000
```

## Acceptance criteria

- [x] `apps/backend-py/main.py` exists and `python apps/backend-py/main.py --help` exits 0. — ran from repo root; exit 0.
- [x] Backend modules, config, and tests that previously lived at `src/`, `config/`, `tests/`, and root `main.py` are reachable from `apps/backend-py`. Root copies are not required after the move if the CLI path above works. — `git mv` completed; `src/` and `main.py` are absent at repo root.
- [x] A health HTTP API listens on port 8000. `GET` against the health route returns a successful JSON or text status without requiring Ollama, Chroma queries, or wiki data. — TestClient unit tests passed; brief Uvicorn check returned `{"status":"ok"}`.
- [x] `requirements.txt` (root or `apps/backend-py`) lists FastAPI and Uvicorn in addition to the existing Python runtime dependencies. — `apps/backend-py/requirements.txt`.
- [x] Existing unit tests still run offline. The backend test command used by the repo exits 0, or the handoff records the exact command and result if the root test entry point is owned by another task. — 307 passed, 1 skipped. Root CI/Makefile still point at the old layout and are owned by later tasks.
- [x] No retrieval default, prompt template, or query-quality behaviour is changed as part of the move. Diff review of `config/` prompt and retrieval sections shows no intentional behaviour change. — config files were renamed only (`git diff -- apps/backend-py/config` empty).

## Not run

- Integration tests that need Ollama/LLM runtime.
- Live wiki ingest/query against Ollama.
- Root CI workflow, Docker build, `setup.sh`, README, and Makefile. Those still reference the pre-move layout and are owned by later tasks.
- Demo notebook execution.

## Deviations from task.md

- Added `httpx`, `pytest`, `pytest-cov`, and `ruff` to backend requirements so TestClient and local checks can run. FastAPI and Uvicorn remain the only new runtime API dependencies.
- Did not add a separate `requirements-dev.txt`.
- Left root `.gitignore` unchanged. A later/other change removed the `tasks/` ignore; that was not part of this task.

## Open questions

- None for this task. Root tooling path updates belong to later sprint tasks.
