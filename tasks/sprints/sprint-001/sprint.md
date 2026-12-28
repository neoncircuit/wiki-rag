# Sprint `sprint-001` Retrospective

**Dates:** 2026-12-27 → 2027-01-10
**Goal:** A developer can clone the repo, run `make dev` or `pnpm dev`, and get a Next.js shell plus a Python health API, even if `.venv` or `node_modules` is missing or broken.
**Outcome:** `partially-completed`

## Results

| Task | Status | Note |
| --- | --- | --- |
| adopt-sprint-system | carried-over | `tasks/`, `AGENTS.md`, and sprint files exist. `task.md` was still `in-progress` at close. |
| move-backend-py | carried-over | `apps/backend-py` exists and the health API files are present. `task.md` was still `todo` at close. |
| scaffold-frontend-ts | carried-over | `apps/frontend-ts` and the root pnpm workspace files exist. `task.md` was still `todo` at close. Port 3000 bind was previously blocked on this host. |
| resilient-dev-boot | carried-over | `Makefile`, `scripts/dev.sh`, and `scripts/ensure-deps.sh` exist. Task status was `review`, not archived as done. |
| update-ci-docs-docker | carried-over | CI, Docker, README, and docs paths match the monorepo layout. Task status was `review`. |
| improve-query-quality | carried-over | Rewrite, retry, and evidence handling landed. Live vague-query quality is still below the specific-question baseline and continues in sprint-002. |

## What Went Well

- The monorepo layout, boot scripts, health API, and frontend shell are present in the working tree.
- Query-quality scaffolding (rewrite, weak-evidence retry, paired analysis) exists and produced a measured baseline on the indexed squid-game wiki.

## What Could Be Improved

- Several `task.md` files were left at `todo` or `in-progress` after later handoffs claimed the work was done.
- Task folders were not archived during the sprint, so `current_sprint.md` checkboxes stayed unticked.
- Live vague questions still miss named characters, and rewrite ran on already specific questions.

## Lessons Learned

- A live paired baseline is required before calling query-quality work complete. Offline tests did not catch rewrite of specific questions or BM25-only hybrid weights.

## Velocity

- Planned: 6 tasks
- Completed: 0 tasks archived as done
- Completion: 0%
- Carried over to: `sprint-002` for remaining query-quality work; sprint-001 layout work is present in the tree but was not formally closed task-by-task

## Scope Changes

- 2026-12-27: User asked to improve answer quality for underspecified prompts. Added `improve-query-quality` without closing sprint-001.
- 2026-12-27: User approved a follow-on query-quality sprint. Closed sprint-001 to open sprint-002.
