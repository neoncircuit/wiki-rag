# Task: Update CI, docs, and Docker

**Sprint:** `sprint-001`
**Created:** 2026-12-27

## Goal

CI, Docker, README, and project docs describe and verify the sprint-001 layout: Python backend in `apps/backend-py`, Next.js frontend in `apps/frontend-ts`, and the `make` / `pnpm` developer commands.

## Constraints & Context

- Depends on the backend move, frontend scaffold, and resilient boot landing first, or documents the target layout those tasks are implementing.
- Do not change query quality, retrieval defaults, or prompt templates.
- Do not add the full dashboard console to docs as if it already exists.
- Wiki isolation, fail-closed config, and offline tests remain documented requirements.
- Tests stay offline. CI must not require a live LLM, wiki network, or real secrets.
- Never document values from `.env` or `.env.local`. Use `.env.example` only.
- Documentation must include mermaid flow diagrams, professional tone, and no emojis.
- Terminal commands in documentation sit in their own fenced snippets with a label before each snippet.

## Acceptance Criteria

- [x] `README.md` tells a developer to clone the repo and run `make setup` then `make dev` or `pnpm dev`, and names ports 8000 (backend health) and 3000 (frontend).
- [x] `docs/architecture.md` and `docs/configuration.md` describe `apps/backend-py`, `apps/frontend-ts`, and `data/` at the repository root. CLI examples use `python apps/backend-py/main.py`.
- [x] CI runs backend lint and tests against the relocated Python tree and runs frontend typecheck. The workflow file references the new paths, not only root `src/` and `tests/`.
- [x] Docker build context and compose services match the sprint-001 layout and can start the backend health API.
- [x] `make lint`, `make test`, and the frontend typecheck command are documented and are the commands a reviewer runs.
- [x] `.env.example` remains the documented source of environment variables. No secret values are added to docs or CI.

## Plan

1. Update README getting-started steps for `make setup`, `make dev`, and `pnpm dev`.
2. Update architecture and configuration docs, including mermaid diagrams, for the monorepo layout and health API.
3. Point CI lint, test, and typecheck at `apps/backend-py` and `apps/frontend-ts`.
4. Update Dockerfile and compose so the image and services follow the new layout.
5. Run `make lint`, `make test`, and frontend typecheck, then record results in `handoff.md`.

## Status

`review`

## Outcome

Fill in when the task closes. What actually happened, and what would a future
reader need to know? This is the raw material for the sprint retrospective.
