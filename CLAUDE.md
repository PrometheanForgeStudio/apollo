# Apollo

Apollo is the asset pipeline and studio web app for the game repository.

## Project layout
- `backend/tools/` — Python asset pipeline (providers, pipeline engine, assets, validation).
- `app/` — Next.js 16 (App Router) Studio web app.
- `components/` — React Studio components.
- `docs/` — architecture, roadmap, integration contract, asset quality, security.
- `tests/` — vitest suite for the Studio web app.

## Commands
- Web app: `npm run typecheck && npm run lint && npm test && npx next build`
- Backend: `cd backend && PYTHONPATH=. python3 -m unittest discover -s tools/tests -t .`

## Agent rules
See `AGENTS.md` (this repo's agent instructions). Start each session by reading
`docs/AGENT_HANDOFF.md`, then the doc for the area you touch.
