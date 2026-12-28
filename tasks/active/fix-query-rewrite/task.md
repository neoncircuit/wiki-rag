# Task: Fix query rewrite

**Sprint:** `sprint-002`
**Created:** 2026-12-27

## Goal

Already specific questions keep their original wording for retrieval, and unusable rewrite output is discarded in favour of the original question.

## Constraints & Context

- Do not rewrite questions that already name a person, title, or other specific entity.
- Reject malformed rewrite output: quotes, JSON fragments, placeholders such as `[Title of Work]`, and empty strings.
- Fall back to the original question when rewrite is unusable.
- Tests stay offline and use fakes. Do not read `.env` or `.env.local`.
- Python type hints and docstrings. Do not git commit.
- Live baseline: rewrite ran on `Who is Seong Gi-hun?` and produced malformed text such as `'Seong Gi-hun profile", "South Korean actor Seong Gi-hun biog'` and `'Main character role in [Title of Work]'`.

## Acceptance Criteria

- [x] `is_underspecified("Who is Seong Gi-hun?")` is false, and `build_retrieval_queries` does not call the rewriter for that question.
- [x] `is_underspecified("Who is the main character?")` is true.
- [x] Rewrite output containing quotes, JSON fragments, `[Title of Work]`, or empty text is rejected and the original question is returned.
- [x] Weak-evidence retry does not rewrite a specific question.
- [x] Unit tests covering the cases above use fakes and do not need network or a real LLM.
- [x] `make test` passes.
- [x] `make lint` passes.

## Plan

1. Tighten underspecified detection so named questions stay specific.
2. Validate rewrite output and fall back to the original question.
3. Skip rewrite on retry when the original question is already specific.
4. Add offline tests and run `make test` and `make lint`.

## Status

`review`

## Outcome

Named questions now skip rewrite. Unusable rewrite text falls back to the original question. Offline tests and lint passed. Live rewrite quality is checked in later sprint tasks.
