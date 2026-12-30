# Current Sprint: `sprint-004`

**Sprint:** `sprint-004`
**Status:** `ACTIVE`
**Dates:** 2026-12-29 → 2027-01-12
**Goal:** Quality scores can be trusted, and the story questions that are still answered wrongly are fixed.

> `Status: IDLE` means no sprint is running — do not invent scope.
> `Status: ACTIVE` means work the tasks listed below.

## Sprint Tasks

Each entry maps to a folder in `tasks/active/`.

- [x] Independently review sprint-003 (`active/review-sprint-003/`)
- [ ] Give the judge full passages (`active/judge-full-context/`)
- [ ] Add fresh held-back questions (`active/fresh-holdout/`)
- [ ] Fix wrong story answers (`active/fix-story-answers/`)
- [ ] Bring agent mode up to date (`active/agent-mode-parity/`)

## Proposed Flow

```mermaid
flowchart TD
    R[review-sprint-003] --> J[judge-full-context]
    J --> H[fresh-holdout]
    H --> F[fix-story-answers]
    F --> A[agent-mode-parity]
```

New questions are written before the fixes, so the fixes cannot influence them.

## Constraints

Rules that apply to every task in this sprint.

- Held-back questions are never used for tuning.
- Paired specific recall stays at 1.000 and vague recall does not fall below 0.933.
- Results are compared over at least three runs.
- Wiki isolation is preserved by `wiki_id`; show-specific settings live in per-wiki configuration.
- Tests stay offline and use fakes.
- Do not read `.env` or `.env.local`.
- Work is reviewed before it is merged.
- Out of scope: conversation memory, spoiler protection, dashboard console.

## Blockers

Anything preventing progress. Add an entry the moment a task is blocked.

- None

## Decisions

Mid-sprint calls worth remembering. One line each.

- 2026-12-29: User approved the sprint-004 scope as drafted.
- 2026-12-29: The blocking "2nd season" bug from the sprint-003 review was fixed first, at the user's request.

## Agent Instructions

1. Read `tasks/index.md`, then this file, before touching any code.
2. Work **only** on tasks listed under "Sprint Tasks".
3. Track progress in `tasks/active/<task-slug>/task.md`; keep scratch context in `notes.md`.
4. On completion: fill in the task's `Outcome`, move the folder to
   `tasks/sprints/sprint-004/tasks/<task-slug>/`, tick the entry here, and log it in
   `tasks/sprints/sprint-004/completed.md`.
5. Do **not** pull work from `tasks/todo.md` unless explicitly told to.
6. Add blockers here immediately; do not work around them silently.
7. At sprint close, write the retrospective before starting anything new.
