# Task: Adopt sprint system

**Sprint:** `sprint-001`
**Created:** 2026-12-27

## Goal

Sprint-001 is ACTIVE with five registered tasks, `AGENTS.md` is project-specific, and `tasks/` is tracked in git so later sprint work has a single source of scope.

## Constraints & Context

- Do not move Python or frontend application code.
- Do not edit `src/`, `tests/`, `main.py`, `config/`, `apps/`, `Makefile`, `package.json`, `pnpm-workspace.yaml`, `setup.sh`, CI, Docker, `README.md`, or `docs/*.md`.
- Do not read, print, or commit `.env` or `.env.local`. `.env.example` is allowed.
- Do not git commit.
- Use the existing scaffolding scripts when they work: `tasks/scripts/new-sprint.sh open` and `tasks/scripts/new-task.sh`.
- Documentation written in this task must be professional and contain no emojis.

## Acceptance Criteria

- [x] `tasks/current_sprint.md` names `sprint-001`, has `Status: ACTIVE`, dates `2026-12-27` to `2027-01-10`, the sprint goal, the five constraints, and all five task slugs.
- [x] These folders exist under `tasks/active/` besides `_template`: `adopt-sprint-system`, `move-backend-py`, `scaffold-frontend-ts`, `resilient-dev-boot`, `update-ci-docs-docker`.
- [x] Each of those five folders contains `task.md`, `notes.md`, `handoff.md`, and `review.md`. Each `task.md` has Goal, Constraints, checkable Acceptance Criteria, Plan, and Status.
- [x] `adopt-sprint-system` has Status `in-progress`. The other four tasks have Status `todo`.
- [x] `AGENTS.md` contains no remaining `<placeholder>` angle-bracket stubs and records the approved invariants, process rules 9-17, sprint-001 scope fence, layout, commands, env vars from `.env.example`, and reviewer commands.
- [x] `.gitignore` does not ignore `tasks/`, and still ignores `.env`, `.venv`, and data runtime artifacts.
- [x] `tasks/todo.md` keeps the historical completed phase checklist and ends with a Backlog section listing the three deferred items.

## Plan

1. Open sprint-001 with `tasks/scripts/new-sprint.sh open` and create the five task folders with `tasks/scripts/new-task.sh`.
2. Fill `tasks/current_sprint.md` and write a real `task.md` for each sprint task. Copy `handoff.md` and `review.md` from the template if the script did not.
3. Rewrite `AGENTS.md`, stop ignoring `tasks/` in `.gitignore`, and add the Backlog section to `tasks/todo.md`.
4. Record verification in `handoff.md`. Leave sprint close and archival to the coordinator after review.

## Status

`in-progress`

## Outcome

Fill in when the task closes. What actually happened, and what would a future
reader need to know? This is the raw material for the sprint retrospective.
