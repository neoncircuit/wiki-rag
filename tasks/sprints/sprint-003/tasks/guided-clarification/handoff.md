# Handoff

## What changed

| File | Change |
| --- | --- |
| `apps/backend-py/src/pipeline/clarification.py` | Detects ambiguous questions and builds the reply |
| `apps/backend-py/src/pipeline/season_catalog.py` | Season `label` and option text |
| `apps/backend-py/src/pipeline/rag_pipeline.py` | Returns the reply with `needs_clarification` |
| `apps/backend-py/config/model_config.yaml` | Season labels for `squid-game` |
| `apps/backend-py/tests/test_clarification.py` | Offline tests |
| `docs/architecture.md`, `docs/configuration.md` | Flow and setting |

## How to verify

```bash
make test
```

```bash
make lint
```

```bash
python apps/backend-py/main.py query squid-game "Who won the first one?"
```

## Not run

- Independent review.

## Open questions

- None
