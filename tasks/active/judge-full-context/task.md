# Task: Give the judge full passages

**Sprint:** `sprint-004`
**Created:** 2026-12-29

## Goal

The judge scores faithfulness against the same text the model answered from.

## Constraints & Context

- `analyze-quality` passes `chunk_preview`, the first 200 characters of each source, to the judge.
- The sprint-003 script `compare.py` already captures the full context and can guide the change.
- User-facing source previews stay short.
- A model does not judge its own answers. `granite4.1:8b` is installed and was the judge in sprint-003.

## Acceptance Criteria

- [ ] The judge receives the full context; an offline test proves it.
- [ ] The judge model can be chosen separately from the chat model.
- [ ] A new faithfulness baseline is recorded from at least three runs, with the spread between runs.
- [ ] A new faithfulness target replaces 9.0, with user approval.
- [ ] `docs/` is updated, and `make test` and `make lint` pass.

## Status

`todo`

## Outcome

Fill in when the task closes. What actually happened, and what would a future
reader need to know? This is the raw material for the sprint retrospective.
