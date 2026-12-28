# Handoff

## What changed

| File | Change |
| --- | --- |
| `apps/backend-py/config/eval/squid_game_newcomer.jsonl` | 31 newcomer questions |
| `apps/backend-py/src/evaluation/newcomer_dataset.py` | Loader and validation |
| `apps/backend-py/src/evaluation/newcomer_analyzer.py` | Deterministic scoring and grouping |
| `apps/backend-py/src/evaluation/newcomer_cli.py` | `analyze-newcomers` command |
| `apps/backend-py/src/evaluation/mlflow_tracker.py` | Extra parameters and per-question score logging |
| `apps/backend-py/main.py` | Registers the command |
| `apps/backend-py/tests/test_newcomer_eval.py` | 18 offline tests |
| `docs/`, `AGENTS.md` | Command, dataset format and layout |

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
- Other chat models; that is `rerun-model-comparison`.

## Deviations from task.md

- Existing LLM-judge scoring is not used, because the judge would be the model under test.

## Open questions

- None
