# Handoff

## What changed

| File | Change |
| --- | --- |
| `tasks/sprints/sprint-003/tasks/rerun-model-comparison/compare.py` | Comparison script |
| `apps/backend-py/src/evaluation/judge.py` | Reads scores from fenced or cut-off replies |
| `apps/backend-py/tests/test_eval_judge.py` | Test for the parser fix |
| `apps/backend-py/config/eval/squid_game_newcomer.jsonl` | Two corrected answer rules |

## How to verify

```bash
make test
```

```bash
make lint
```

## Not run

- Independent review.

## Open questions

- None
