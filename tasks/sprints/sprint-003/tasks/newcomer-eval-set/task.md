# Task: Build newcomer evaluation set

**Sprint:** `sprint-003`
**Created:** 2026-12-28

## Goal

A fixed set of newcomer questions measures how well people with no knowledge of the show are served, with a held-back part that cannot be tuned against.

## Constraints & Context

- Store beside `apps/backend-py/config/eval/squid_game_paired.jsonl`; reuse the existing evaluators where they fit.
- Expected sources must be checked against indexed page titles.
- Include season wording, spin-off traps (*The Challenge*, the American series), ambiguous questions, and basic questions such as "What is this show about?".

## Acceptance Criteria

- [x] The dataset holds at least 25 questions, each marked `tune` or `holdout`, with about one third `holdout`.
- [x] Each row records expected sources, or that a clarifying question is expected.
- [x] An offline test checks the schema and the split.
- [x] A baseline run reports `tune` and `holdout` separately, is logged to MLflow, and is recorded in `notes.md`.
- [x] `make test` and `make lint` pass.

## Status

`review`

## Outcome

31 questions: 19 `tune`, 12 `holdout`. The `analyze-newcomers` command scores them without an LLM judge and logs to MLflow. Season questions pass 33 percent of the time in both splits, and answers often cite the reality show. See `notes.md` for the baseline.
