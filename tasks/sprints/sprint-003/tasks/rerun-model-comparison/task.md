# Task: Rerun model comparison

**Sprint:** `sprint-003`
**Created:** 2026-12-28

## Goal

The default chat model is chosen on newcomer questions, by a judge that is not a candidate.

## Constraints & Context

- Candidates: `mistral`, `qwen2.5:3b`, `gemma3:4b`. Embeddings stay on `nomic-embed-text`.
- On vague questions in the last run, `qwen2.5:3b` and `gemma3:4b` scored above `mistral` for faithfulness (8.867 and 9.067 against 8.267), but `mistral` was the judge.
- A paid or cloud judge needs user approval. No new model is downloaded without checking fit.

## Acceptance Criteria

- [x] All candidates run on the `holdout` questions and the paired set with the same non-candidate judge.
- [x] Invented player numbers are counted per model.
- [x] Runs are logged to MLflow.
- [x] `notes.md` records the results and a recommendation; the default changes only with user approval.

## Status

`review`

## Outcome

No candidate is clearly better, so `mistral` stays the default. `gemma3:4b` is the closest alternative. `holdout` is scored by fixed rules, and `granite4.1:8b` judged faithfulness for every model. Independent review is outstanding.
