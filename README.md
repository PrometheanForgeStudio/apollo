# Apollo

A local-first studio for making game assets. Apollo plans, runs, checks, versions and packages
asset work across existing tools (Blender, Godot, Unreal, Unity, AssetFurnace, ACE-Step and more),
and says truthfully what ran, where, under which licence, and whether the result is game-ready.

Built on [prometheus-shadcn](https://github.com/Promethean-Works/prometheus-shadcn) (Next.js +
shadcn/ui served by FastAPI). `.template.json` records from which commit; keep it, updating from
the template needs it.

## Start

Needs Node 20.9+, [pnpm](https://pnpm.io), [uv](https://docs.astral.sh/uv/) and Python 3.11+.

```sh
pnpm install
cd apps/server && uv run apollo serve --data-dir ../../.dev-data/dev --reload
pnpm dev   # in another terminal, at the repo root: http://localhost:3000
```

The first visit asks you to create the admin account. Then name your game repository under
Settings → Game project (the asset library works without one).

To run the built app from the server alone:

```sh
pnpm build
APOLLO_WEB_DIR=$PWD/apps/web/out sh -c 'cd apps/server && uv run apollo serve'   # http://127.0.0.1:8420
```

Optional tools are found automatically (or set `APOLLO_BLENDER`, `APOLLO_GODOT`): Blender 4.2+,
Godot 4.3+, ffmpeg.

## Pages

| Page | What it does |
| ---- | ------------ |
| Dashboard | Assets, gates waiting on you, running work |
| Assets | The library. New asset: brief, pipeline, plan, run. Each asset: versions, stages, 3D view, checks, licence, provenance, export, comparison |
| Reviews | Approve or reject the stages that wait for a person |
| Runs | Pipeline runs with live logs and the files they wrote; heavy work queues |
| Providers | What each tool or model can do, whether it runs here, its licence; and the connected apps |
| Files | Source assets, and the game repository's docs, manifests and screenshots |
| Models | Kiln models: builds, review sheets and Kiln Studio notes |
| Commands | A form for every `python -m tools` command |
| Assistant | Chat with a model, or with Claude Code, Codex, omp, Hermes, OpenCode and other agents working in your game repository |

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
cd apps/server && uv run ruff check . && uv run pytest -q
cd packages/pipeline && python3 -m unittest discover -s tools/tests -t .
```

Docs: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md),
[docs/SECURITY.md](docs/SECURITY.md).

## License

Apache 2.0: see [LICENSE](LICENSE). Tools and models Apollo calls keep their own licences.
