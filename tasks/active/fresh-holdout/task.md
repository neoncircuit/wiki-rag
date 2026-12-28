# Task: Add fresh held-back questions

**Sprint:** `sprint-004`
**Created:** 2026-12-29

## Goal

Improvements are measured on questions whose answers have not been read during development.

## Constraints & Context

- The answers to the current 12 `holdout` questions were read in sprint-003.
- Write the questions before `fix-story-answers` starts.
- Expected facts are checked against indexed wiki pages, not memory.
- Avoid rules that a wrong answer can pass, such as single words like "no".

## Acceptance Criteria

- [ ] At least 20 new `holdout` questions cover seasons, characters, games and ambiguous wording.
- [ ] The previous `holdout` questions move to `tune`, and the change is recorded.
- [ ] A baseline with three runs is logged to MLflow before any fix.
- [ ] `make test` and `make lint` pass.

## Status

`todo`

## Outcome

Fill in when the task closes. What actually happened, and what would a future
reader need to know? This is the raw material for the sprint retrospective.
