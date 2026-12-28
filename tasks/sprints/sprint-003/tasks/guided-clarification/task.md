# Task: Ask guided clarifying questions

**Sprint:** `sprint-003`
**Created:** 2026-12-28

## Goal

An ambiguous question gets a short clarifying question that lists the options in plain words.

## Constraints & Context

- Replaces the flat `AMBIGUOUS_EDITION_ANSWER` refusal in `edition_scope.py`.
- Options come from per-wiki configuration, not from the model.
- Depends on `season-scope`.

## Acceptance Criteria

- [x] "Who won that year's games?", "Who won the first one?" and "Who won the last one?" return a question listing the options, for example "Season 1 (33rd Games, 2020)".
- [x] A wiki without configured options keeps the current general message.
- [x] The result can be told apart from an insufficient-evidence answer by the `needs_clarification` field, which `analyze-newcomers` already checks.
- [x] Questions that already name a season, edition or year are not interrupted; tests cover this.
- [x] `make test` and `make lint` pass.

## Status

`review`

## Outcome

Ambiguous questions now get a question listing the seasons. All three evaluation questions pass in every run (previously 0). Paired recall is unchanged at 1.000 specific and 0.933 vague. Independent review is outstanding.
