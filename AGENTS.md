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

Apollo is a game studio; assets are one area of it (`docs/GAME_STUDIO.md`). Start every session by reading `docs/AGENT_HANDOFF.md` (current state, next steps), then the doc for
the area you touch: `docs/ARCHITECTURE.md`, `docs/INTEGRATION_CONTRACT.md`, `docs/PIPELINES.md`,
`docs/ASSET_QUALITY.md`, `docs/SECURITY.md`. The roadmap and task contracts are in `docs/ROADMAP.md`.

## Branching

Never commit on `main`: work on a feature branch and merge through a pull request.

## Plugins

`hephaestus` and `muse` follow the [plugin standard](https://github.com/PrometheanForgeStudio/prometheus-shadcn/blob/main/docs/PLUGIN_STANDARD.md): layout, names and releases. Read it
before changing either, and their own `AGENTS.md`. Their paths below (`server/...`) are in their
repositories.

## Constitution (non-negotiable)

1. **Truth over appearance.** Never claim a feature, test result, benchmark, API capability or
   licence clearance that you have not verified. A mock run is not a real run. Unknown licences stay `unknown`.
2. **Cross-platform.** Windows, Linux and macOS; any hardware (CUDA, ROCm, Metal, DirectML/Vulkan, CPU).
   Use `pathlib`, argv lists (never `shell=True` or `/bin/sh -c`), `tools.core.procs` for subprocesses,
   `tools.core.locate` to find programs. Declare provider OS/accelerator support honestly.
3. **Stdlib-only Python core** (the plugins, `packages/apollo`, `pipeline`). Heavy dependencies live in providers' own environments.
4. **Licences.** The game is commercial and sold in the EU. A model whose weights are non-commercial,
   or whose licence excludes a territory, is offered with a warning that the person using Apollo has to
   approve (owner, 2026-12-26; `server/hephaestus/optin.py`, in the engine's repository). Never approve one for them, never make such a
   model a default, never install or run it without that approval, and keep its output marked. The
   known ones are in `server/hephaestus/lib/licences.py` there.
5. **Ask first** before: downloads of models or large packages, paid/remote services, writing into a
   game repository, destructive migrations, system-level changes. Never auto-run downloaded install scripts.
6. **Never overwrite** user changes or earlier asset versions. Revisions are new versions.
7. **Deterministic stages.** Agents may plan; asset processing runs through explicit, tested pipeline stages.
   Two exceptions, for making and changing a model, each ending as a new version: a script from the web
   app's own buttons is saved and approved first (ADR 0008); an agent's `run_build_script` is saved and
   run by Apollo in a background Blender without approval (ADR 0011). Blender MCP is offered only while a switched-on skill needs it;
   its code runs unapproved and unsandboxed (ADR 0014).
8. **Game code** (ADR 0009). An agent works on a Git branch of the game project, never its main branch;
   the person reviews the diff and merges. Apollo does not merge or push on its own. A folder that is
   not a Git repository gets no agent code changes. The first run of a changed branch asks first.
   Unreal gameplay code is C++. Fab and Quixel only through Epic's own interfaces; never buy or claim.

## Conventions

- The engine (`hephaestus`) imports neither `muse` nor games, and `muse` no games. What the engine
  needs from the app, it asks the profile (`apollo_games/profile.py`); tests enforce this.
- New capability → provider following `docs/PLUGIN_SDK.md`: a model or anything with an install gets
  its own folder in `server/muse/models/`; a plain tool a module in `server/muse/providers/`.
- New workflow node → one module in `server/muse/workflow/catalog/<family>/` and its line in the catalog's
  `__init__.py` (a game node: in `workflow/game_catalog.py`). What sets it apart goes in its `NodeType` (flags, hooks), never as its name in the compiler.
- New engine-internal step → a module in `server/muse/pipelines/steps/`; new built-in pipeline → one in
  `pipelines/builtin/`, listed in `pipelines/registry.py`.
- New `apollo` command → a module with `NAME`, `ORDER`, `add` and `run`, found by itself: the engine's
  in `server/hephaestus/cli/`, media and asset ones in `server/muse/cli/`.
- New studio route → the area's module in `apps/server/src/prometheus/studio/api/`; a new area has its
  own router, listed in that package's `_AREAS`.
- A new Downloads tab row → `ROWS` and `RECIPES` in the model folder's `component.py` (a program on the
  machine: `TOOLS` in that project's `components/tools.py`). A new check or output format → a function
  in `server/muse/outputs/`.
- One concern per module. Split a module that has grown a second one.
- New CLI command → it appears in the UI automatically (schema); add a page only when needed.
- Apollo's server code is `apps/server/src/prometheus/studio`, its web code `apps/web/**/studio*` and the
  feature `apps/web/features/studio.ts`. Keep other template files as they are, so template updates apply.
- After changing a server route, run `pnpm gen:api`.
- UI copy: plain, short, says what happened. Status words: generated / processed / validated / engine-verified / exported.
- Secrets only from env or the OS keychain; never in manifests or logs.

## Commands

```bash
pnpm lint && pnpm check:i18n && pnpm typecheck && pnpm build
python3 scripts/plugins.py   # the plugins' checkouts, for the tests below
cd apps/server && uv run ruff check . && uv run pytest -q
cd packages/pipeline && python3 -m unittest discover -s tools/tests -t .
```

## Definition of done

See `docs/DEVELOPMENT.md` §6. Update `CHANGELOG.md` and `docs/AGENT_HANDOFF.md` before ending a session.
