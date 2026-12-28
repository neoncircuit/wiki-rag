# Scratchpad & Notes

Disposable working memory for this task. Anything permanent belongs in
`task.md`, `docs/`, or the sprint retrospective — not here.

## Observations

- `tasks/scripts/new-sprint.sh open` created `tasks/sprints/sprint-001/` and marked `current_sprint.md` ACTIVE.
- `tasks/scripts/new-task.sh` copies `task.md` and `notes.md` only. `handoff.md` and `review.md` were copied from `tasks/active/_template/` afterwards.
- Passing `--title` with spaces through the Windows-to-WSL wrapper truncated titles to the first word. Folders were created with the correct slugs; titles were then written into `task.md` and `current_sprint.md` by hand.
- Process rules 9-17 were copied from the previous `AGENTS.md`. Rule 12's `<design doc>` stub was replaced with `docs/architecture.md` so `AGENTS.md` has no remaining angle-bracket placeholders.

## Attempted Approaches

What was tried, and why it did or did not work. Prevents repeating dead ends.

- Chained `new-task.sh --title "..."` calls in one `wsl bash -lc` invocation. Quote handling dropped the remaining arguments, so later tasks were created one command at a time without `--title`.

## Blockers / Questions

- None for this task. Application layout commands in `AGENTS.md` describe the sprint-001 target; `Makefile` and `apps/` are owned by other tasks.

## References

Links, file paths, and commands worth keeping.

- `tasks/scripts/new-sprint.sh open`
- `tasks/scripts/new-task.sh <slug>`
- `tasks/index.md`
- `.env.example`
