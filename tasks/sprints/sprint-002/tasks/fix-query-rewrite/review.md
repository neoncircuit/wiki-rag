# Review

Written at sprint close. The file previously held the unfilled template, whose default
verdict is `PASS`, so no review had taken place before this one.

**Date:** 2026-12-28
**Verdict:** `PASS`

## Findings

| # | Severity | Location | Finding | Fix |
| --- | --- | --- | --- | --- |
| 1 | Warning | `apps/backend-py/src/retrieval/query_rewriter.py` | `is_usable_rewrite` rejects any apostrophe, so a valid rewrite such as "Gi-hun's childhood friend" is discarded. The criterion asks to reject quotes, not possessives. | Allow an apostrophe between letters. |

## Residual risk

- The fallback is the original question, so the effect is a lost improvement, not a wrong query.

## Verification run

```text
make lint   # ruff check, ruff format --check, eslint: exit 0
make test   # 377 passed, 1 skipped
```
