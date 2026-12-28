# Task: Scaffold Next.js frontend

**Sprint:** `sprint-001`
**Created:** 2026-12-27

## Goal

A Next.js TypeScript shell lives in `apps/frontend-ts`, is part of the root pnpm workspace, and serves a page on port 3000 that can reach the Python health API.

## Constraints & Context

- The Next.js app talks to the Python HTTP API only. It does not import Chroma, Ollama, or Python `src/` modules.
- Sprint 001 is a shell only. Do not build register, index, list, remove, chat, eval, or retrieval-mode UI.
- No query-quality, retrieval default, or prompt template changes.
- Generated Next.js and lockfile artifacts are regenerated, not hand-edited.
- Allowed frontend dependencies: Next.js, React, TypeScript, and the root pnpm workspace tooling.
- Tests stay offline. Do not add a frontend test that requires a live LLM or wiki network.
- Other sprint tasks own the Python move, resilient boot, CI, docs, and Docker updates.

## Acceptance Criteria

- [ ] `apps/frontend-ts` contains a Next.js TypeScript application with its own `package.json`.
- [ ] Root `package.json` and `pnpm-workspace.yaml` include `apps/frontend-ts` as a workspace package.
- [ ] After dependencies are installed, the frontend typecheck command for `apps/frontend-ts` exits 0.
- [ ] Starting the frontend serves the Next.js shell on port 3000.
- [ ] Source under `apps/frontend-ts` does not import `chromadb`, Ollama clients, or Python modules. A search of frontend source for those imports returns no matches.
- [ ] The shell does not implement the full dashboard console (no register/index/chat/eval screens).

## Plan

1. Add root pnpm workspace files if they are not already present, scoped to this frontend package.
2. Scaffold `apps/frontend-ts` as a Next.js TypeScript app.
3. Add a minimal shell page that can call the Python health API over HTTP.
4. Run frontend typecheck and confirm the app listens on port 3000.
5. Record commands and results in `handoff.md`.

## Status

`todo`

## Outcome

Fill in when the task closes. What actually happened, and what would a future
reader need to know? This is the raw material for the sprint retrospective.
