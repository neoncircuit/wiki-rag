# Agent notes for `apps/frontend-ts`

Follow the repository rules in the root [`AGENTS.md`](../../AGENTS.md).

This directory is the Next.js shell. It talks to the Python HTTP API only. It does not import Chroma, Ollama, or backend `src/` modules.

<!-- BEGIN:nextjs-agent-upgrade -->

## Next.js upgrade reminders

Upgrade reminders emitted by this project's installed Next.js CLI during `next dev` or `next build` are part of the `experimental.agentUpgrade` workflow. Follow these reminders' instructions while respecting user instructions declining upgrades.

<!-- END:nextjs-agent-upgrade -->
