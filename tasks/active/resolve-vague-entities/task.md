# Task: Resolve vague entities

**Sprint:** `sprint-002`
**Created:** 2026-12-27

## Goal

Underspecified questions such as `Who is the main character?` are rewritten or expanded into wiki-searchable terms using retrieved evidence or a constrained rewrite, without requiring the user to type the exact page title.

## Constraints & Context

- Keep wiki isolation by `wiki_id` on every retrieval call.
- Do not require the user to type the exact page title.
- Tests stay offline and use fakes.
- After the code change, live-query `Who is the main character?` and report whether Seong Gi-hun is named and sourced.
- Python type hints and docstrings. Do not git commit.

## Acceptance Criteria

- [x] An underspecified question triggers a constrained rewrite or evidence-based expansion before the final retrieval pass.
- [x] Evidence expansion uses retrieved page titles from the same `wiki_id` and does not query another wiki.
- [x] Unit tests with fakes cover vague-entity expansion and wiki isolation.
- [x] Live query `Who is the main character?` against squid-game is run, and notes record whether the answer names Seong Gi-hun and whether sources include that page.
- [x] `make test` passes.
- [x] `make lint` passes.

## Plan

1. Add evidence-based title expansion for underspecified questions.
2. Keep constrained rewrite as a fallback when first-pass evidence has no usable titles.
3. Add offline tests.
4. Run the live vague question and record the result.

## Status

`review`

## Outcome

Underspecified questions now receive lexical expansions, overlapping evidence titles, and a constrained rewrite. Live `Who is the main character?` named and sourced Seong Gi-hun. The answer still hedges and includes unrelated cast details.
