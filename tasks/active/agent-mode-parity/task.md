# Task: Bring agent mode up to date

**Sprint:** `sprint-004`
**Created:** 2026-12-29

## Goal

Agent mode gives newcomers the same season scoping, clarifying questions and term explanations as the normal mode.

## Constraints & Context

- `RetrievalAgent` has its own retrieval path and also uses vector-only retrieval.
- Reuse the existing modules rather than copying their logic.
- Adaptive mode sends complex questions to the agent, so it is affected too.

## Acceptance Criteria

- [ ] "Who won the first one?" returns `needs_clarification` in agent and adaptive modes.
- [ ] "Who won season 1?" in agent mode does not use reality-show pages.
- [ ] Offline tests cover both modes.
- [ ] `docs/architecture.md` no longer lists this as a gap, and `make test` and `make lint` pass.

## Status

`todo`

## Outcome

Fill in when the task closes. What actually happened, and what would a future
reader need to know? This is the raw material for the sprint retrospective.
