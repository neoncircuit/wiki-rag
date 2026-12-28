# Task: Tighten answer generation

**Sprint:** `sprint-002`
**Created:** 2026-12-27

## Goal

When the right page is retrieved, the answer states the asked fact first, without trivia dumps or unsupported hedges, while still refusing when evidence is missing.

## Constraints & Context

- If the right page is retrieved, the answer should state the asked fact first.
- Avoid trivia dumps and unsupported hedges when the context contains the answer.
- Keep insufficiency behaviour when evidence is missing.
- Live-check `Who is Seong Gi-hun?` and `What happens in the first game?`.
- Tests stay offline. Do not git commit.

## Acceptance Criteria

- [x] RAG prompt templates instruct the model to state the asked fact first and to avoid trivia dumps and unsupported hedges when the context contains the answer.
- [x] Empty retrieval still returns the insufficiency statement and does not call the generator.
- [x] Offline tests cover the prompt contract and empty-evidence path.
- [x] Live query `Who is Seong Gi-hun?` is run and notes record whether the answer names the protagonist or Player 456.
- [x] Live query `What happens in the first game?` is run and notes record whether Red Light, Green Light or the freeze/move rule is stated.
- [x] `make test` passes.
- [x] `make lint` passes.

## Plan

1. Tighten `prompt_templates.yaml` and the default prompt fallback.
2. Keep empty-evidence refusal unchanged.
3. Add or update offline tests.
4. Run the two live questions and record results.

## Status

`review`

## Outcome

Prompt templates now require the asked fact first and discourage trivia and hedges. Live Gi-hun answer named the protagonist in the first sentence. Live first-game answer named Red Light, Green Light and the move/stop rule. Player 456 was absent from the Gi-hun top-5 chunks.
