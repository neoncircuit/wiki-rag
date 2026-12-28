# Handoff

## What changed

| File | Change |
| --- | --- |
| `apps/backend-py/src/pipeline/plain_language.py` | Term explanations and list note |
| `apps/backend-py/src/pipeline/rag_pipeline.py` | Applies both |
| `apps/backend-py/config/model_config.yaml` | `glossary` for `squid-game` |
| `apps/backend-py/tests/test_plain_language.py` | Offline tests |
| `docs/architecture.md`, `docs/configuration.md` | Flow and setting |

## How to verify

```bash
make test
```

```bash
make lint
```

```bash
python apps/backend-py/main.py query squid-game "Who runs the games?"
```

## Not run

- Independent review.

## Open questions

- Should the 9.0 faithfulness target be reset once the judge sees full passages?
