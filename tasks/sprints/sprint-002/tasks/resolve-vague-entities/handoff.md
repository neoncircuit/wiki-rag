# Handoff

Written by the coder when implementation stops. The reviewer treats everything here
as a claim to verify, not as fact.

## What changed

| File | Change |
| --- | --- |
| `apps/backend-py/src/retrieval/lexical_expand.py` | Deterministic wiki-searchable expansions for vague phrases. |
| `apps/backend-py/src/pipeline/vague_resolution.py` | Evidence-title expansion and constrained rewrite, scoped by wiki_id. |
| `apps/backend-py/src/pipeline/query_retrieval.py` | Adds lexical expansions for underspecified questions. |
| `apps/backend-py/src/pipeline/rag_pipeline.py` | Runs vague resolution after retrieval. |
| `apps/backend-py/src/retrieval/query_rewriter.py` | Constrained rewrite using retrieved titles. |
| `apps/backend-py/tests/test_vague_resolution.py` | Offline coverage for expansion, isolation, and title filtering. |
| `docs/architecture.md` | Documents lexical expansion and title resolution. |

## How to verify

```text
make test
# 354 passed, 1 skipped expected after this task; confirm on rerun

python apps/backend-py/main.py query squid-game "Who is the main character?"
# Answer named Seong Gi-hun; sources included Seong Gi-hun
```

## Acceptance criteria

- [x] Underspecified questions expand before the final retrieval pass.
- [x] Expansion stays on the requested wiki_id — unit tests assert wiki_id on every retrieve/query call.
- [x] Offline tests with fakes.
- [x] Live query recorded in notes.md.
- [x] `make test` — 354 passed, 1 skipped.
- [x] `make lint` — exit 0.

## Not run

- Full paired analysis. That belongs to later tasks.

## Deviations from task.md

- Added deterministic lexical expansions after the first live run retrieved the wrong pages from unconstrained title expansion.

## Open questions

- None
