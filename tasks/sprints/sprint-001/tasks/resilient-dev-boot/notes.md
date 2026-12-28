# Scratchpad & Notes

Disposable working memory for this task. Anything permanent belongs in
`task.md`, `docs/`, or the sprint retrospective — not here.

## Observations

- Port 3000 on this WSL host was already listening on `127.0.0.1:3000`. Boot scanned to 3001.
- Preferred backend port 8000 was free during the main boot check. A later check occupied 8000 and confirmed scan to 8001.
- `NEXT_PUBLIC_API_BASE_URL` is passed at process start so the health page targets the chosen backend port.
- Backend CORS now includes `FRONTEND_ORIGIN` from the boot script, plus the matching `127.0.0.1` twin.
- Root pnpm workspace install created `pnpm-lock.yaml` at the repo root. The nested `apps/frontend-ts/pnpm-lock.yaml` was removed so the workspace lockfile is the source of truth.
- Next.js printed that it generated upgrade instructions in `apps/frontend-ts/AGENTS.md` during `next dev`.

## Attempted Approaches

- Port fallback scans upward from the preferred port for 20 ports, rather than hardcoding 3001 or 8001.
- Ensure/repair lives in `scripts/ensure-deps.sh`. `scripts/dev.sh` runs ensure, selects ports, starts both servers, and retries start once if the first start fails.

## Blockers / Questions

- None.

## References

- `scripts/ensure-deps.sh`
- `scripts/dev.sh`
- `Makefile`
- `setup.sh`
