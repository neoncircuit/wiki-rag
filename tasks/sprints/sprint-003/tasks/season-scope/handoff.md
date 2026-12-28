# Handoff

## What changed

| File | Change |
| --- | --- |
| `apps/backend-py/src/pipeline/season_catalog.py` | Season mapping and detection |
| `apps/backend-py/src/pipeline/season_scope.py` | Query, retrieval and prompt helpers |
| `apps/backend-py/src/pipeline/rag_pipeline.py` | Applies season scoping |
| `apps/backend-py/src/indexing/vector_store.py` | `get_page_chunks` |
| `apps/backend-py/config/model_config.yaml` | `series` section for `squid-game` |
| `apps/backend-py/config/eval/squid_game_newcomer.jsonl` | Three stricter scoring rules |
| `apps/backend-py/tests/test_season_scope.py` | Offline tests |
| `docs/architecture.md`, `docs/configuration.md` | Flow and settings |

## How to verify

```bash
make test
```

```bash
make lint
```

```bash
python apps/backend-py/main.py analyze-newcomers squid-game --split all --repeats 3
```

## Not run

- Independent review.

## Open questions

- None
