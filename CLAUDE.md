# Apollo

Apollo is a local-first game studio (ADR 0009): the asset pipeline and the studio web app around a game project.

## Project layout
- `apps/web/` — Next.js 16 static app (from the prometheus-shadcn template) with Apollo's pages.
- `apps/server/` — FastAPI server; Apollo's part is `src/prometheus/studio`.
- `packages/studio-server/` — `muse_studio`: projects, asset library, task board, agent team, autopilot and
  agent-drawn pages; the app plugs in through `muse_studio.host` (`prometheus/studio/studio_host.py`).
- The engine (`hephaestus`: workflows, runs, downloads; `hephaestus_server`: its routes) is a
  plugin from https://github.com/PrometheanForgeStudio/hephaestus, pinned in
  `apps/server/src/prometheus/app.json`. The app plugs in through `hephaestus_server.host`
  (`prometheus/studio/engine_host.py`). Tests and the CLI use `python3 scripts/engine.py`'s checkout.
- `packages/muse/` — what creative apps share: media and 3D providers, nodes and pipelines.
- `packages/apollo/` — games only (`apollo_games`): game engines, templates, game tooling.
- `packages/pipeline/` — the way in (`python -m tools`), old module names, project config and tests.
  Imports only go down: `hephaestus` <- `muse` <- `apollo_games` (ADR 0013).
- `packages/flow-editor/` — the workflow editor and its graph model, on the template's `flow`; the app
  gives it run results, wheel families, icons and file upload (`components/studio/editor-host.ts`).
- `packages/studio-web/` — the web side of `muse_studio`: the studio client, live refresh, page context and
  shared page parts; the studio's features move here in later steps.
- `packages/ui/`, `packages/app-shell/`, `packages/flow/`, `packages/api-client/` and the like — template packages.
- `docs/` — architecture, roadmap, integration contract, asset quality, security.

## Commands
- Web: `pnpm lint && pnpm check:i18n && pnpm typecheck && pnpm build`
- Server: `cd apps/server && uv run ruff check . ../../packages/studio-server && uv run pytest -q`
- Pipeline: `cd packages/pipeline && python3 -m unittest discover -s tools/tests -t .`
- Engine checkout, needed by the tests below and above: `python3 scripts/engine.py`
- Muse: `cd packages/muse && python3 -m unittest discover -s tests -t .`

## Agent rules
See `AGENTS.md` (this repo's agent instructions). Start each session by reading
`docs/AGENT_HANDOFF.md`, then the doc for the area you touch.
