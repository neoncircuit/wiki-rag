# Current Sprint: `sprint-003`

**Sprint:** `sprint-003`
**Status:** `ACTIVE`
**Dates:** 2026-12-28 → 2027-01-11
**Goal:** A user who has never seen the show can ask in everyday terms and get a correct answer, or a clarifying question that teaches them the options.

> `Status: IDLE` means no sprint is running — do not invent scope.
> `Status: ACTIVE` means work the tasks listed below.

## Sprint Tasks

Each entry maps to a folder in `tasks/active/`.

- [x] Build newcomer evaluation set (`active/newcomer-eval-set/`) (awaiting review)
- [x] Scope season questions (`active/season-scope/`) (awaiting review)
- [x] Ask guided clarifying questions (`active/guided-clarification/`) (awaiting review)
- [x] Explain wiki terms plainly (`active/plain-language-answers/`) (awaiting review)
- [x] Rerun model comparison (`active/rerun-model-comparison/`) (awaiting review)

## Evidence

Twelve newcomer questions were run live on 2026-12-28 (mistral, hybrid retrieval). Seven were acceptable. The rest:

| Question | Result | Cause |
| --- | --- | --- |
| Who won season 1? | "Mai", winner of the reality show *The Challenge* | `who won` is replaced by `Squid Games winner`, so "season 1" never reaches retrieval |
| Who won season 2? | Claims there is no information about a second season | Same |
| What happened in season 2? | Describes minor players 163 and 092 | `Season 2 (Squid Game)` is not retrieved |
| Who dies in season 3? | Names one minor player as if complete | `Season 3 (Squid Game)` is not retrieved |
| Who won the first one? | "Unknown", with no guidance | Ambiguous between first season and first edition |

Two further gaps:

- Newcomers say "season"; the wiki says "33rd Squid Game". Code handles editions and years, but not seasons.
- Phrases in `lexical_expand.py` closely match the paired evaluation questions, so vague recall of 0.933 probably overstates results on unseen wording.

## Proposed Flow

```mermaid
flowchart TD
    Q[User question] --> S{Names a season, edition or year?}
    S -->|Season| M[Resolve to main-series season page and its edition]
    S -->|Edition or year| E[Existing edition and year scoping]
    S -->|Neither| A{Could mean several events?}
    A -->|Yes| C[Ask which one, listing the options in plain words]
    A -->|No| V[Existing vague-question handling]
    M --> R[Retrieve within wiki_id]
    E --> R
    V --> R
    R --> G[Answer, explaining wiki terms on first use]
```

## Constraints

Rules that apply to every task in this sprint.

- Order: `newcomer-eval-set`, `season-scope`, then `guided-clarification` and `plain-language-answers`, then `rerun-model-comparison`.
- Held-back questions are never used for tuning.
- Paired specific recall stays at 1.000 and vague recall does not fall below 0.933.
- Wiki isolation is preserved by `wiki_id`; squid-game specifics live in per-wiki configuration.
- Tests stay offline and use fakes.
- Do not read `.env` or `.env.local`.
- The human decides when to commit.
- Out of scope: conversation memory, spoiler protection, dashboard console.

## Blockers

Anything preventing progress. Add an entry the moment a task is blocked.

- None

## Decisions

Mid-sprint calls worth remembering. One line each.

- 2026-12-28: User approved sprint-003 as drafted. Sprint-002 closed with one task carried over.

## Agent Instructions

1. Read `tasks/index.md`, then this file, before touching any code.
2. Work **only** on tasks listed under "Sprint Tasks".
3. Track progress in `tasks/active/<task-slug>/task.md`; keep scratch context in `notes.md`.
4. On completion: fill in the task's `Outcome`, move the folder to
   `tasks/sprints/sprint-003/tasks/<task-slug>/`, tick the entry here, and log it in
   `tasks/sprints/sprint-003/completed.md`.
5. Do **not** pull work from `tasks/todo.md` unless explicitly told to.
6. Add blockers here immediately; do not work around them silently.
7. At sprint close, write the retrospective before starting anything new.
