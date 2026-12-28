# Handoff

Written by the coder when implementation stops. The reviewer treats everything here
as a claim to verify, not as fact.

## What changed

| File | Change |
| --- | --- |
| `tasks/current_sprint.md` | Opened sprint-001 as ACTIVE with dates, goal, constraints, and five tasks |
| `tasks/sprints/sprint-001/` | Created by `tasks/scripts/new-sprint.sh open` |
| `tasks/active/adopt-sprint-system/` | Task folder with filled `task.md`; status `in-progress` |
| `tasks/active/move-backend-py/` | Task folder with filled `task.md`; status `todo` |
| `tasks/active/scaffold-frontend-ts/` | Task folder with filled `task.md`; status `todo` |
| `tasks/active/resilient-dev-boot/` | Task folder with filled `task.md`; status `todo` |
| `tasks/active/update-ci-docs-docker/` | Task folder with filled `task.md`; status `todo` |
| `AGENTS.md` | Replaced template stubs with wiki-rag invariants, layout, commands, and env |
| `.gitignore` | Stopped ignoring `tasks/`; kept `.env`, `.venv`, and data runtime ignores |
| `tasks/todo.md` | Kept the historical checklist and added a Backlog section |

`new-task.sh` copies only `task.md` and `notes.md`. `handoff.md` and `review.md` were copied from `tasks/active/_template/` into each of the five folders.

## How to verify

```text
grep -E 'Sprint:|Status:|Dates:' tasks/current_sprint.md
# Sprint sprint-001, Status ACTIVE, Dates 2026-12-27 to 2027-01-10

ls tasks/active
# _template adopt-sprint-system move-backend-py resilient-dev-boot scaffold-frontend-ts update-ci-docs-docker

ls tasks/active/adopt-sprint-system
# handoff.md notes.md review.md task.md
# same four files exist in the other four task folders

grep -n '<' AGENTS.md
# no matches

grep -n tasks .gitignore
# no matches

git check-ignore -v .env .venv
# both ignored

git status --short -- tasks
# tasks files appear as untracked or modified; they are not ignored

tail tasks/todo.md
# Backlog section with the three deferred items
```

## Acceptance criteria

- [x] `tasks/current_sprint.md` is ACTIVE sprint-001 with the required dates, goal, constraints, and five task slugs — read the file
- [x] Five task folders exist under `tasks/active/` besides `_template` — `ls tasks/active`
- [x] Each task folder has `task.md`, `notes.md`, `handoff.md`, and `review.md`; each `task.md` has Goal, Constraints, Acceptance Criteria, Plan, and Status — directory listing and file reads
- [x] `adopt-sprint-system` is `in-progress`; the other four tasks are `todo` — `grep` of each Status section
- [x] `AGENTS.md` has no angle-bracket placeholder stubs and includes invariants, rules 9-17, scope fence, layout, commands, env, and reviewer commands — file read and `grep '<'`
- [x] `.gitignore` does not ignore `tasks/`, and still ignores `.env`, `.venv`, and data runtime artifacts — file read, `git check-ignore`, and `git status --short -- tasks`
- [x] `tasks/todo.md` keeps the historical checklist and ends with the Backlog section — file read

## Not run

- `make lint`, `make test`, and frontend typecheck were not run. This task did not change application code, and those entry points are owned by other sprint tasks.
- Application boot on ports 8000 and 3000 was not run.
- `.env` and `.env.local` were not opened.

## Deviations from task.md

- Process rule 12 originally contained the stub `<design doc>`. Rules 9-17 were otherwise copied verbatim; that stub was replaced with `docs/architecture.md` so `AGENTS.md` has no remaining angle-bracket placeholders.
- `new-task.sh --title` values with spaces were truncated by the Windows-to-WSL wrapper. Task titles were written directly into `task.md` and `current_sprint.md` after the folders existed.

## Open questions

- None
