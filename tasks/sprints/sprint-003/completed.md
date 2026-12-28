# Sprint `sprint-003` — Completed Work

Chronological log of everything that shipped. The corresponding task folders
live in `tasks/` beside this file.

| Date | Task | What shipped | Verified by |
| --- | --- | --- | --- |
| 2026-12-28 | newcomer-eval-set | Newcomer questions and the `analyze-newcomers` command | `make test`, MLflow baseline |
| 2026-12-29 | season-scope | Season detection, page selection and spin-off filtering | `make test`, newcomer and paired runs |
| 2026-12-29 | guided-clarification | Clarifying question listing the seasons | `make test`, newcomer and paired runs |
| 2026-12-29 | plain-language-answers | Term explanations and partial-list note | `make test`, newcomer and paired runs |
| 2026-12-29 | rerun-model-comparison | Three-model comparison and judge parser fix | `make test`, MLflow runs |

All work is in commit `7389a3b`, merged to `master` in `866a364`.

## Not Completed

- Independent review of all five tasks. It is in `tasks/todo.md`.
- The paired faithfulness target of 9.0 in `plain-language-answers`.
