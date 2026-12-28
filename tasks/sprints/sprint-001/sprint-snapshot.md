# Current Sprint: `sprint-001`

**Sprint:** `sprint-001`
**Status:** `ACTIVE`
**Dates:** 2026-12-27 → 2027-01-10
**Goal:** A developer can clone the repo, run `make dev` or `pnpm dev`, and get a Next.js shell plus a Python health API, even if `.venv` or `node_modules` is missing or broken.

> `Status: IDLE` means no sprint is running — do not invent scope.
> `Status: ACTIVE` means work the tasks listed below.

## Sprint Tasks

Each entry maps to a folder in `tasks/active/`.

- [ ] Adopt sprint system (`active/adopt-sprint-system/`)
- [ ] Move backend to apps/backend-py (`active/move-backend-py/`)
- [ ] Scaffold Next.js frontend (`active/scaffold-frontend-ts/`)
- [ ] Resilient dev boot (`active/resilient-dev-boot/`)
- [ ] Update CI, docs, and Docker (`active/update-ci-docs-docker/`)
- [ ] Improve query quality for underspecified prompts (`active/improve-query-quality/`)

## Constraints

Rules that apply to every task in this sprint.

- No full dashboard console.
- Wiki isolation is preserved.
- Tests stay offline.
- Query-quality work is in scope only for `improve-query-quality`, which the user explicitly requested.

## Blockers

Anything preventing progress. Add an entry the moment a task is blocked.

- None

## Decisions

Mid-sprint calls worth remembering. One line each.

- 2026-12-27: User asked to improve answer quality for underspecified prompts. Added `improve-query-quality` without closing sprint-001.

## Agent Instructions

1. Read `tasks/index.md`, then this file, before touching any code.
2. Work **only** on tasks listed under "Sprint Tasks".
3. Track progress in `tasks/active/{task-slug}/task.md`; keep scratch context in `notes.md`.
4. On completion: fill in the task's `Outcome`, move the folder to
   `tasks/sprints/sprint-001/tasks/{task-slug}/`, tick the entry here, and log it in
   `tasks/sprints/sprint-001/completed.md`.
5. Do **not** pull work from `tasks/todo.md` unless explicitly told to.
6. Add blockers here immediately; do not work around them silently.
7. At sprint close, write the retrospective before starting anything new.
