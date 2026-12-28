# Review

Persisted by the main agent from the code-reviewer's report. This file is the input
to the human's commit decision; it is not written by the reviewer directly.

**Date:** 2026-12-27
**Verdict:** `PASS`

`Verdict` is exactly one of `PASS`, `CHANGES REQUESTED`, `BLOCKED`. The SessionStart
hook and the status line read this line to decide which role is needed next.

## Findings

Each finding is tied to an acceptance criterion or to a hard rule number in
`AGENTS.md`. An untethered finding is a wish, not a defect.

| # | Severity | Location | Finding | Fix |
| --- | --- | --- | --- | --- |
| 1 | Suggestion | live eval | Offline tests cannot prove answer quality on a real wiki. | Re-index a wiki, restore the eval JSONL, and run retrieval eval plus a few natural questions. |

## Residual risk

- Live rewrite quality depends on the local LLM and was not measured.
- Agent mode still uses vector-only retrieval.
- No conversation memory for vague follow-ups across turns.
- Prompt tightening cannot force a small local model to obey the insufficiency contract.

## Verification run

```text
python apps/backend-py/main.py query --help
# exit 0

make test
# 326 passed, 1 skipped, exit 0

make lint
# exit 0

pnpm --filter frontend-ts typecheck
# exit 0
```
