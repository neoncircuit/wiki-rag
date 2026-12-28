# Tasks System Contract

This folder manages active development work, scratchpad context, and task execution.

Long-term project knowledge, conventions, and architecture belong in `docs/`, not here.

## Directory Layout

```text
tasks/
├── index.md                 # This file — the system contract
├── current_sprint.md        # The active sprint: goal, scope, blockers
├── todo.md                  # Backlog — explicitly NOT in scope for the agent
├── active/                  # Tasks belonging to the current sprint
│   └── _template/           # task.md, notes.md, handoff.md, review.md (not a task)
├── sprints/                 # Sprint history
│   ├── _template/           # Sprint scaffolding (not a sprint)
│   └── sprint-NNN/          # One folder per sprint
│       ├── sprint.md            # Retrospective and velocity
│       ├── completed.md         # Log of what actually shipped
│       ├── sprint-snapshot.md   # current_sprint.md as it looked when closed
│       └── tasks/               # That sprint's task folders
├── done/                    # Tasks that finished outside any sprint
└── scripts/                 # Scaffolding helpers
```

Two conventions carry the whole design:

- **Underscore prefix means scaffolding.** Anything named `_template` is never a task and never a sprint. Do not list it as work or load it as context.
- **Sprint numbers are three digits and zero-padded.** `sprint-001`, `sprint-002`, … so directories sort chronologically and never collide.

## Lifecycle

```text
todo.md ──plan──▶ current_sprint.md ──work──▶ active/<task-slug>/
                          │
                          └──close──▶ sprints/sprint-NNN/
```

1. Work is captured in `todo.md` (backlog) or directly in a sprint.
2. At sprint planning, tasks move into `current_sprint.md` and get a folder in `active/`.
3. Work happens only in `active/`.
4. At sprint close, task folders move into `sprints/sprint-NNN/tasks/` and the retrospective is written.

## Directory Conventions

### Current Sprint

`tasks/current_sprint.md` is the single source of truth for what is in scope right now.

- It is the only place sprint scope is declared.
- It carries a `Status:` of `ACTIVE` or `IDLE`.
- When `Status:` is `IDLE`, no sprint is running — the agent must ask what to work on rather than inventing scope.

### Active Tasks

Active work lives in isolated folders inside `tasks/active/`.

Pattern: `tasks/active/<task-slug>/`

Examples: `tasks/active/fix-pagination-bug/`, `tasks/active/refactor-auth-middleware/`

Each task folder holds four files:

- `task.md` — goal, constraints, acceptance criteria, status, outcome
- `notes.md` — disposable scratchpad
- `handoff.md` — the coder's record: what changed, how to verify it, what was not run
- `review.md` — the reviewer's verdict and findings

`Status` in `task.md` is exactly one of `todo`, `in-progress`, `blocked`, `review`, `done`.

Every active task belongs to the current sprint. A folder in `active/` that is not listed in `current_sprint.md` is a process bug — either add it to the sprint or move it to `done/`.

### Sprint History

Completed sprints are immutable records.

Pattern: `tasks/sprints/sprint-NNN/`

Never edit a closed sprint except to append a lesson that was lost. Its value is that it does not change.

### Done

`tasks/done/<task-slug>/` holds tasks completed or abandoned outside of any sprint. If a task finished during a sprint, it belongs in that sprint's `tasks/` instead.

### Backlog

`tasks/todo.md` is uncommitted work. See the agent rules below.

## Agent Rules & Workflow

### 1. Context Loading

- **Always start** by reading `tasks/index.md` and `tasks/current_sprint.md`.
- **Only load** `task.md` and `notes.md` for a task you are actively executing.
- **Never load** all of `tasks/active/` at once.
- **Never load** `tasks/sprints/` unless the user asks for a retrospective or history.
- **Never load** `tasks/todo.md` merely to find something to do.
- **Read `docs/`** for established conventions and long-term knowledge.

### 2. During Execution

- Work only on tasks listed in `current_sprint.md`.
- Update `active/<task-slug>/task.md` as you go: tick acceptance criteria, change status.
- Append debugging steps, dead ends, and raw context to `active/<task-slug>/notes.md`.
- Record a blocker in `current_sprint.md` the moment it appears. Do not silently route around it.
- Do not widen scope to fix adjacent problems. Note them in `todo.md` instead.

### 3. Task Completion

1. Fill in the `Outcome` section of `task.md`.
2. Move `active/<task-slug>/` to `sprints/sprint-NNN/tasks/<task-slug>/`.
3. Append a row to `sprints/sprint-NNN/completed.md`.
4. Tick the task in `current_sprint.md`.
5. Run the project's verification commands before calling it done.

### 4. Sprint Close

1. Run `tasks/scripts/new-sprint.sh close` to archive task folders and snapshot the sprint.
2. Complete `sprints/sprint-NNN/sprint.md`: results, what went well, what did not, velocity.
3. **Distill:** any reusable lesson in a task's `notes.md` gets promoted to the relevant file in `docs/`. A lesson trapped in an archived note will be relearned.
4. Run `tasks/scripts/new-sprint.sh open` to start the next sprint and pull in backlog items.

### 5. Task Creation

- Work for the current sprint → `tasks/scripts/new-task.sh <slug>`.
- Work for later → add it to `tasks/todo.md`.
- Never create a folder in `active/` without also listing it in `current_sprint.md`.

## Scaffolding Helpers

All helpers live in `tasks/scripts/` and operate relative to `tasks/`, wherever you call them from.

```bash
tasks/scripts/new-task.sh fix-pagination-bug      # scaffold a task + register it in the sprint
tasks/scripts/new-sprint.sh open                  # open the next sprint
tasks/scripts/new-sprint.sh close                 # archive the current sprint, reset to IDLE
tasks/scripts/new-project-tasks.sh ~/code/new-app # install this system into another repo
```

`tasks/current_sprint.md` is the live file. Its pristine source is `tasks/sprints/_template/current_sprint.md` — edit the template if you want the shape of every future sprint to change.

## Reusing This System

This folder is project-agnostic by design and ships with the starter template, so it
needs no project-specific edits before first use.

**Starting a project from the template:** nothing to do. `tasks/` is already pristine.
Open the first sprint:

```bash
tasks/scripts/new-sprint.sh open
```

**Adding the system to an existing repo** that was not started from the template:

```bash
tasks/scripts/new-project-tasks.sh /path/to/project
```

That copies the contract, live files, templates, and scripts with no task history
attached.

The only file worth editing once per project is `tasks/sprints/_template/current_sprint.md`
— change it only if you want the shape of every future sprint to differ.
