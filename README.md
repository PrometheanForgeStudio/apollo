# Apollo

A local-first game studio: design, build, play and export a game with agents, and make its
assets. Apollo plans, runs, checks, versions and packages work across existing tools (Blender, Godot, Unreal, Unity, Pixal3D, ACE-Step and more),
and says truthfully what ran, where, under which licence, and whether the result is game-ready.

Built on [prometheus-shadcn](https://github.com/PrometheanForgeStudio/prometheus-shadcn) (Next.js +
shadcn/ui served by FastAPI). `.template.json` records from which commit; keep it, updating from
the template needs it.

## Start

Needs Node 20.9+, [pnpm](https://pnpm.io), [uv](https://docs.astral.sh/uv/) and Python 3.11+.

```sh
pnpm install
pnpm dev   # both: web on http://localhost:3000, API on :8420
```

The first visit asks you to create the admin account. Then open your game's folder with the
project button in the header: it keeps the project's assets in `apollo/` inside it.

To run the built app from the server alone:

```sh
pnpm build
APOLLO_WEB_DIR=$PWD/apps/web/out sh -c 'cd apps/server && uv run apollo serve'   # http://127.0.0.1:8420
```

Optional tools are found automatically (or set `APOLLO_BLENDER`, `APOLLO_GODOT`): Blender 4.2+,
Godot 4.3+, ffmpeg.

## Pages

[docs/USER_GUIDE.md](docs/USER_GUIDE.md) shows every screen and explains it.

| Page | What it does |
| ---- | ------------ |
| Overview | Game brief, tasks, engine and last results, assets, gates waiting on you, running work |
| Board | The tasks as columns; drag one onto Agent running to start an agent |
| Design | The game design document, page by page |
| Assistant | Chat with a model, or with Claude Code, Codex, omp, Hermes, OpenCode and other agents working in your game repository |
| Build | A task's branch: criteria and diff, then merge or discard |
| Play | Run the game or a branch, read the log, pin notes on pictures, test and export |
| Assets | The library. New asset, batches, imports; each asset's versions, 3D view, checks, licence, provenance and export |
| Files | Source assets, and the game repository's docs, manifests and screenshots |
| Reviews | Approve or reject the stages that wait for a person |
| Runs | Pipeline runs and commands with live logs and the files they wrote |
| Models & tools | What each tool or model can do, whether it runs here, its licence, downloads and connected apps |
| Settings | Projects, AI providers, agent skills, users, appearance, audit log, MCP, automation, updates |

## Layout

```
apps/web/            Next.js static app (template) + Apollo's pages
apps/server/         FastAPI server (template); Apollo's part is src/prometheus/studio
packages/pipeline/   the asset pipeline: `python -m tools`, standard library only
packages/ui/         shadcn components
packages/api-client/ generated API client
```

## Checks

```sh
pnpm lint && pnpm check:i18n && pnpm typecheck && pnpm build
python3 scripts/engine.py   # the engine's checkout, for tests
cd apps/server && uv run ruff check . ../../packages/studio-server && uv run pytest -q
cd packages/pipeline && python3 -m unittest discover -s tools/tests -t .
```

Docs: [user guide](docs/USER_GUIDE.md), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md),
[docs/SECURITY.md](docs/SECURITY.md).

## License

Apache 2.0: see [LICENSE](LICENSE). Tools and models Apollo calls keep their own licences.
