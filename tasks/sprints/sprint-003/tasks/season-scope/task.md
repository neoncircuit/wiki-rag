# Task: Scope season questions

**Sprint:** `sprint-003`
**Created:** 2026-12-28

## Goal

Questions that mention a season are answered from the correct main-series season or its edition.

## Constraints & Context

- Carries over the critical finding from sprint-002 `fix-remaining-vague-misses`.
- Follow the pattern in `edition_scope.py` and `year_scope.py`. Expansion currently replaces the question in `query_retrieval.py`.
- Keep the season-to-edition mapping in per-wiki configuration, checked against wiki pages.
- A season can cover part of an edition, so do not report an edition's winner as the winner of an earlier season.

## Acceptance Criteria

- [x] "Season 2", "season two" and "second season" are all detected.
- [x] "What games are in the first season?" does not list games from the reality show.
- [x] Season `answer_pass` improves on the baseline of 0.333 in both splits, measured with three runs.
- [x] Lexical expansion keeps the season; an offline test covers "Who won season 1?".
- [x] Main-series pages are preferred unless the question names a spin-off; tests cover both directions.
- [x] Live, "Who won season 1?" names Seong Gi-hun, and the season 2 and season 3 questions retrieve their main-series season pages.
- [x] At least 90 percent of season questions retrieve an expected page, with `holdout` reported separately.
- [x] Paired recall stays within the sprint constraints.
- [x] `docs/architecture.md` is updated, and `make test` and `make lint` pass.

## Status

`review`

## Outcome

Season `answer_pass` rose from 0.259 to 0.704 on `tune` and from 0.333 to 0.810 on `holdout` (three runs, `mistral`). Expected pages were retrieved for every question, and no answer cited the reality show. Paired recall is unchanged at 1.000 specific and 0.933 vague. Independent review is outstanding.
