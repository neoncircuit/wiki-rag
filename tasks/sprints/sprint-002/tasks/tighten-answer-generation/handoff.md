# Handoff

Written by the coder when implementation stops. The reviewer treats everything here
as a claim to verify, not as fact.

## What changed

| File | Change |
| --- | --- |
| `apps/backend-py/config/prompt_templates.yaml` | Direct-answer, first-sentence, no-trivia, no-hedge instructions. |
| `apps/backend-py/src/pipeline/rag_pipeline.py` | Default prompts match the tighter contract. |
| `apps/backend-py/src/retrieval/evidence.py` | Partial-evidence note asks for the asked fact first. |
| `apps/backend-py/tests/test_query_quality.py` | Prompt-contract coverage. |
| `docs/configuration.md` | Documents the generation contract. |

## How to verify

```text
make test
# 355 passed, 1 skipped

make lint
# exit 0

python apps/backend-py/main.py query squid-game "Who is Seong Gi-hun?"
# First sentence named the main protagonist; Seong Gi-hun sourced

python apps/backend-py/main.py query squid-game "What happens in the first game?"
# Named Red Light, Green Light and move/stop rules
```

## Acceptance criteria

- [x] Prompt templates updated.
- [x] Empty retrieval still skips generation — existing test.
- [x] Offline tests cover prompt contract.
- [x] Live Gi-hun query recorded in notes.md.
- [x] Live first-game query recorded in notes.md.
- [x] `make test` and `make lint` passed.

## Not run

- Full paired generation scoring. That belongs to `rerun-quality-analysis`.

## Deviations from task.md

- None

## Open questions

- None
