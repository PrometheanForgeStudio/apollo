<!-- BEGIN:nextjs-agent-rules -->

## This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->

<!-- BEGIN:nextjs-agent-upgrade -->

## Next.js upgrade reminders

Upgrade reminders emitted by this project's installed Next.js CLI during `next dev` or `next build` are part of the `experimental.agentUpgrade` workflow. Follow these reminders' instructions while respecting user instructions declining upgrades.

<!-- END:nextjs-agent-upgrade -->

# Apollo: rules for coding agents

Start every session by reading `docs/AGENT_HANDOFF.md` (current state, next steps), then the doc for
the area you touch: `docs/ARCHITECTURE.md`, `docs/INTEGRATION_CONTRACT.md`, `docs/PIPELINES.md`,
`docs/ASSET_QUALITY.md`, `docs/SECURITY.md`. The roadmap and task contracts are in `docs/ROADMAP.md`.

## Branching

Never commit on `main`: work on a feature branch and merge through a pull request.

## Constitution (non-negotiable)

1. **Truth over appearance.** Never claim a feature, test result, benchmark, API capability or
   licence clearance that you have not verified. A mock run is not a real run. Unknown licences stay `unknown`.
2. **Cross-platform.** Windows, Linux and macOS; any hardware (CUDA, ROCm, Metal, DirectML/Vulkan, CPU).
   Use `pathlib`, argv lists (never `shell=True` or `/bin/sh -c`), `tools.core.procs` for subprocesses,
   `tools.core.locate` to find programs. Declare provider OS/accelerator support honestly.
3. **Stdlib-only Python core** (`packages/pipeline/tools`). Heavy dependencies live in providers' own environments.
4. **Licences.** The game is commercial and sold in the EU. A model whose weights are non-commercial,
   or whose licence excludes a territory, is offered with a warning that the person using Apollo has to
   approve (owner, 2026-12-26; `tools/core/optin.py`). Never approve one for them, never make such a
   model a default, never install or run it without that approval, and keep its output marked. The
   known ones are in `tools/lib/licences.py` and `docs/RESEARCH/LICENSING.md`.
5. **Ask first** before: downloads of models or large packages, paid/remote services, writing into a
   game repository, destructive migrations, system-level changes. Never auto-run downloaded install scripts.
6. **Never overwrite** user changes or earlier asset versions. Revisions are new versions.
7. **Deterministic stages.** Agents may plan; asset processing runs through explicit, tested pipeline stages.
   Two exceptions, for making and changing a model: a script run by Apollo is saved, approved first and
   written as a new version (ADR 0008); an agent may also work directly in the person's open Blender
   through Blender MCP, with no approval, and import the result as a new version (ADR 0010).

## Conventions

- New capability → provider in `packages/pipeline/tools/core/providers/` following `docs/PLUGIN_SDK.md`.
- New CLI command → it appears in the UI automatically (schema); add a page only when needed.
- Apollo's server code is `apps/server/src/prometheus/studio`, its web code `apps/web/**/studio*` and the
  feature `apps/web/features/studio.ts`. Keep other template files as they are, so template updates apply.
- After changing a server route, run `pnpm gen:api`.
- UI copy: plain, short, says what happened. Status words: generated / processed / validated / engine-verified / exported.
- Secrets only from env or the OS keychain; never in manifests or logs.

## Commands

```bash
pnpm lint && pnpm check:i18n && pnpm typecheck && pnpm build
cd apps/server && uv run ruff check . && uv run pytest -q
cd packages/pipeline && python3 -m unittest discover -s tools/tests -t .
```

## Definition of done

See `docs/DEVELOPMENT.md` §6. Update `CHANGELOG.md` and `docs/AGENT_HANDOFF.md` before ending a session.
