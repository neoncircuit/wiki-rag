# Scratchpad & Notes

Disposable working memory for this task. Anything permanent belongs in
`task.md`, `docs/`, or the sprint retrospective — not here.

## Observations

- Node v24.21.0 and pnpm 12.6.0 were already available in WSL. Corepack was present and unused.
- Latest `typescript@7` and `eslint@10` broke `eslint-config-next@16.5.3`. Pinned `typescript@5.9.3` and `eslint@9.39.5`.
- `next build` rewrote `tsconfig.json` (`jsx: react-jsx`) and kept `strict: true`.
- `next dev` generated `apps/frontend-ts/AGENTS.md` until `agentRules: false` was set. The generated file was deleted.
- Port 3000 on this machine is held by Docker Desktop (`com.docker.backend.exe`, PID 28016), which redirects `/` to `/dashboard`.

## Attempted Approaches

- Manual App Router scaffold instead of `create-next-app`, to keep the tree small.
- Client-side health fetch so loading, ok, and error states are visible without crashing the page when the backend is down.

## Blockers / Questions

- Root workspace files were out of scope and still missing at handoff.
- Default `pnpm dev` cannot bind port 3000 while Docker Desktop holds it.

## References

- `apps/frontend-ts/lib/health.ts`
- `GET /health` on `NEXT_PUBLIC_API_BASE_URL` (default `http://localhost:8000`)

## Themes

- No Odysseus reference was found in the repo. The console now offers Ithaca (default editorial), Aegean, Bronze, and Night voyage. Choice persists in `wiki-rag-theme`; legacy `light`/`dark` values still resolve.
