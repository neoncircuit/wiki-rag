# Sprint `sprint-002` — Completed Work

Chronological log of everything actually finished. The corresponding task folders
live in `tasks/` beside this file.

| Date | Task | What shipped | Verified by |
| --- | --- | --- | --- |
| 2026-12-28 | fix-query-rewrite | Rewrite skipped for named questions; unusable output rejected | `make test`, review |
| 2026-12-28 | resolve-vague-entities | Vague-question expansion within one `wiki_id` | `make test`, review |
| 2026-12-28 | retune-hybrid-weights | Equal hybrid weights for squid-game | Paired results files, review |
| 2026-12-28 | tighten-answer-generation | Fact-first prompt templates | `make test`, review |
| 2026-12-28 | rerun-quality-analysis | Paired comparison with the baseline | Paired results files, review |

Dates are the review dates. All work is in commit `33c19cc`.

## Not Completed

- fix-remaining-vague-misses — shipped, but review requested changes. The fix continues in sprint-003 as `season-scope` and `newcomer-eval-set`.
