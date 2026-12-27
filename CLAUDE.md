# Apollo

Apollo is a local-first game studio (ADR 0009): the asset pipeline and the studio web app around a game project.

## Project layout
- `apps/web/` — Next.js 16 static app (from the prometheus-shadcn template) with Apollo's pages.
- `apps/server/` — FastAPI server; Apollo's part is `src/prometheus/studio`.
- `packages/pipeline/` — Python asset pipeline (providers, pipeline engine, assets, validation).
- `packages/ui/`, `packages/api-client/` — template packages.
- `docs/` — architecture, roadmap, integration contract, asset quality, security.

## Commands
- Web: `pnpm lint && pnpm check:i18n && pnpm typecheck && pnpm build`
- Server: `cd apps/server && uv run ruff check . && uv run pytest -q`
- Pipeline: `cd packages/pipeline && python3 -m unittest discover -s tools/tests -t .`

## Agent rules
See `AGENTS.md` (this repo's agent instructions). Start each session by reading
`docs/AGENT_HANDOFF.md`, then the doc for the area you touch.
