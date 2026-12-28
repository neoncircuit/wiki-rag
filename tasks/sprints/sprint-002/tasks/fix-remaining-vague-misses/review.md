# Review

Written at sprint close. The file previously held the unfilled template, whose default
verdict is `PASS`, so no review had taken place before this one.

**Date:** 2026-12-28
**Verdict:** `CHANGES REQUESTED`

## Findings

| # | Severity | Location | Finding | Fix |
| --- | --- | --- | --- | --- |
| 1 | Critical | `apps/backend-py/src/pipeline/query_retrieval.py` | Lexical terms replace the whole question, which drops qualifiers. "Who won season 1?" is searched as "Squid Games winner" and is answered with the winner of The Challenge. "Who was the old man in season 2?" is searched as "old man". The answer is about the wrong series, against hard rule 2. | Keep season qualifiers when expanding. Carried to sprint-003 `season-scope`. |
| 2 | Warning | `apps/backend-py/src/retrieval/lexical_expand.py` | Phrases such as "loud woman" and "masked guy" match the paired evaluation questions, so the vague recall of 1.000 was measured on tuned wording. | Measure on held-back questions. Carried to sprint-003 `newcomer-eval-set`. |

## Residual risk

- All written acceptance criteria were met; the findings concern behaviour they did not cover.

## Verification run

```text
make lint   # ruff check, ruff format --check, eslint: exit 0
make test   # 377 passed, 1 skipped
```
