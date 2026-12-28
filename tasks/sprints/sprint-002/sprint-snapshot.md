# Current Sprint: `sprint-002`

**Sprint:** `sprint-002`
**Status:** `ACTIVE`
**Dates:** 2026-12-27 → 2027-01-10
**Goal:** Vague questions retrieve and answer as reliably as their specific counterparts.

> `Status: IDLE` means no sprint is running — do not invent scope.
> `Status: ACTIVE` means work the tasks listed below.

## Sprint Tasks

Each entry maps to a folder in `tasks/active/`.

- [x] Fix query rewrite (`active/fix-query-rewrite/`)
- [x] Resolve vague entities (`active/resolve-vague-entities/`)
- [x] Retune hybrid weights (`active/retune-hybrid-weights/`)
- [x] Tighten answer generation (`active/tighten-answer-generation/`)
- [x] Rerun quality analysis (`active/rerun-quality-analysis/`)
- [ ] Fix remaining vague misses (`active/fix-remaining-vague-misses/`)

## Constraints

Rules that apply to every task in this sprint.

- No full dashboard console.
- Wiki isolation is preserved by `wiki_id`.
- Tests stay offline and use fakes.
- Do not read `.env` or `.env.local`.
- Do not git commit. (Lifted by the user on 2026-12-28; work committed as `33c19cc`.)
- Keep query-quality changes only if vague metrics or live vague answers improve without wrecking specific answers.

## Blockers

Anything preventing progress. Add an entry the moment a task is blocked.

- None

## Decisions

Mid-sprint calls worth remembering. One line each.

- 2026-12-27: User approved sprint-002. Vague questions should retrieve and answer as reliably as their specific counterparts.
- Baseline paired retrieval `data/eval/results/paired_20261227_153637.json`: specific recall 0.700, vague recall 0.400, gap 0.300; specific MRR 0.550, vague MRR 0.175, gap 0.375.
- Final retrieval rerun `data/eval/results/paired_sprint002_final_retrieval.json`: specific recall 1.000, vague recall 0.500, gap 0.500; specific MRR 0.833, vague MRR 0.208, gap 0.625.
- squid-game hybrid weights changed from vector 0.0 / BM25 1.0 to 1.0 / 1.0 after paired measurement.
- Remaining-miss retrieval rerun `data/eval/results/paired_sprint002_remaining_misses_retrieval.json`: specific recall 1.000, vague recall 1.000; specific MRR 0.733, vague MRR 0.853.

## Agent Instructions

1. Read `tasks/index.md`, then this file, before touching any code.
2. Work **only** on tasks listed under "Sprint Tasks".
3. Track progress in `tasks/active/<task-slug>/task.md`; keep scratch context in `notes.md`.
4. On completion: fill in the task's `Outcome`, move the folder to
   `tasks/sprints/sprint-002/tasks/<task-slug>/`, tick the entry here, and log it in
   `tasks/sprints/sprint-002/completed.md`.
5. Do **not** pull work from `tasks/todo.md` unless explicitly told to.
6. Add blockers here immediately; do not work around them silently.
7. At sprint close, write the retrospective before starting anything new.
