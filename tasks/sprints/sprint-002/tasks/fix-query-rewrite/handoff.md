# Handoff

Written by the coder when implementation stops. The reviewer treats everything here
as a claim to verify, not as fact.

## What changed

| File | Change |
| --- | --- |
| `apps/backend-py/src/retrieval/evidence.py` | Named questions are specific even when short. |
| `apps/backend-py/src/retrieval/query_rewriter.py` | Rejects quoted, JSON-like, placeholder, and empty rewrites. |
| `apps/backend-py/src/pipeline/query_retrieval.py` | Weak retry rewrites only underspecified questions. |
| `apps/backend-py/tests/test_query_quality.py` | Offline coverage for specific skip, malformed rewrite, and retry. |
| `docs/architecture.md`, `docs/configuration.md` | Documents specific-question skip and rewrite fallback. |

## How to verify

```text
make test
# 345 passed, 1 skipped, exit 0

make lint
# ruff check, ruff format --check, frontend eslint; exit 0
```

## Acceptance criteria

- [x] Named short questions skip rewrite — `test_short_named_question_is_specific` and `test_short_named_question_skips_rewrite`.
- [x] Main-character question stays underspecified — `test_main_character_question_is_underspecified`.
- [x] Malformed rewrite falls back — quote, placeholder, empty, and JSON tests.
- [x] Specific retry does not rewrite — `test_specific_question_retry_does_not_rewrite`.
- [x] Tests use fakes.
- [x] `make test` passes.
- [x] `make lint` passes.

## Not run

- Live rewrite of `Who is Seong Gi-hun?` after this change. Later sprint tasks run live queries.

## Deviations from task.md

- None

## Open questions

- None
