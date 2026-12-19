# Apollo

A local-first studio for making game assets. Apollo plans, runs, checks, versions and packages
asset work across existing tools (Blender, Godot, AssetFurnace, ACE-Step, coding agents, and more
to come), and says truthfully what ran, where, under which licence, and whether the result is
game-ready. It runs on Windows, Linux and macOS, on any hardware: providers declare what they need
and Apollo tells you what runs on your machine.

Next.js 16 with shadcn/ui for the interface; a stdlib-only Python backend (`python -m tools`).

> **Status (2026-12-18): Milestone A done (audit, research, architecture, docs).** The asset library,
> provider registry and the first complete pipeline (`prop-3d` for Godot) are in progress; see
> [docs/ROADMAP.md](docs/ROADMAP.md) and [docs/AGENT_HANDOFF.md](docs/AGENT_HANDOFF.md).
> Some Create-page workflows need commands that live in the game repository, not this backend
> ([docs/KNOWN_ISSUES.md](docs/KNOWN_ISSUES.md)).

## Quick start

```bash
cd apollo
npm install
echo 'STUDIO_REPO_ROOT=/path/to/game-repo' > .env.local   # Windows: Set-Content .env.local 'STUDIO_REPO_ROOT=C:\path\to\game-repo'
npm run dev        # http://127.0.0.1:4851 (PORT overrides)
```

The Python backend needs only Python 3.11+:

```bash
cd backend
PYTHONPATH=. python3 -m tools --help      # Windows: $env:PYTHONPATH="."; py -3 -m tools --help
```

Optional tools are found automatically (or set `APOLLO_BLENDER`, `APOLLO_GODOT`): Blender 4.2+,
Godot 4.3+, ffmpeg. Full setup and every setting: [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).

Apollo only listens on localhost and refuses requests from other sites (`proxy.ts`), because it runs
commands on this machine. See [docs/SECURITY.md](docs/SECURITY.md).

## Pages

| Page | What it does |
| ---- | ------------ |
| Create asset | 3D model: the default path from CLAUDE.md as seven steps (concept views → raw model from Pixal3D → Kiln model → build → review → owner approval in Kiln Studio → install), each step a job whose results show up under it. Also pictures, music, materials and MetaHumans |
| Agents | Conversations with any of the four agent programs, in a role (Technical Artist, Unreal Engineer, QA, fresh reviewer…), with a model and permission mode. Tool calls fold open; pictures and models they name show inline. Each conversation keeps its session, so the agent remembers it |
| All tools | A form for every `python -m tools` command, drawn from the CLI itself |
| Jobs | Every run, with its live log and the files it wrote |
| Models | Every `python -m tools model` model: builds with a 3D viewer, review sheets, the log, Kiln Studio notes from all its builds, and actions (build, review, fresh reviewer agent, send open notes to an agent, record approval, install) |
| Library | `source-assets/`, `docs/` and manifests, with previews |
| Connected tools | Kiln Studio, AssetFurnace, the Unreal editor, Blender, FLUX, ACE-Step, NgenSprite and the agent programs: whether each is up, and Kiln, AssetFurnace and NgenSprite opened inside the Studio |

## How it works

- **Commands are read from the CLI.** `python -m tools.lib.schema` prints every command and option as JSON
  (`backend/tools/lib/schema.py`); a new command or option shows up in the forms with no change here. The server
  builds the arguments from that schema (`lib/argv.ts`); it never runs a command line sent by the browser.
- **Jobs outlive the web server.** Each runs detached in its own process group, with its output in
  `.data/jobs/<id>/log` and its exit code in `.data/jobs/<id>/exit` (`lib/server/jobs.ts`). There is no
  time limit (the project's no-`timeout` rule). Stop only asks the process to end, and the page asks first.
- **What a job made** is every file under `source-assets/`, `tools/manifests/` and `docs/07-production/`
  written while it ran, plus files its log names.
- **Agents** are the programs' own headless modes (`lib/runners.ts`), one adapter each: how to start a
  turn, how the next turn finds the same session, the permission modes, and how its JSON output becomes
  the transcript. Claude Code and oh-my-pi take a session id we choose; OpenCode and Hermes print theirs
  and it is read back from the first turn's log. Agents load their own MCP servers (assetfurnace,
  blender-kiln, unreal, ngensprite…), so they can drive those tools.
- **Kiln Studio** is read through its own HTTP API (`source-assets/models/.kiln-studio/server.json` says where it
  listens). It lists files, not models: a model's notes are gathered from `<name>` and every `<name>/review/b<N>/<name>`.

## Settings

| Variable | Default |
| -------- | ------- |
| `STUDIO_REPO_ROOT` | none: required, set in `.env.local` |
| `STUDIO_PYTHON` | `python3` |
| `BACKEND_DIR` | `apollo/backend` |
| `APOLLO_ASSETFURNACE_DIR`, `APOLLO_ACESTEP_DIR` | as in `tools/lib/ai_defaults.py` |

`STUDIO_REPO_ROOT` points to the game repository root.
Working files live under `~/apollo/source-assets/` (shared; not inside the repo).
`BACKEND_DIR` points to the directory containing the `tools/` Python package that implements the pipelines.

## Multi-project support

Apollo can run alongside multiple repositories. Each project keeps its own data — jobs, threads, decisions — isolated from the others.

### Default project

When no project is selected, Apollo behaves exactly as before: `STUDIO_REPO_ROOT` sets the repo root, working files live under `source-assets/` (shared), and `.data/` lives at the repo root. The default project is named `"default"`.

### Named projects

A named project lives at `userdata/projects/<name>/` and contains:

| File | What it holds |
| ---- | ------------- |
| `project.json` | name, repo_root, paths |
| `.data/` | jobs, threads, decisions for this project only |

Each project's `.data/` mirrors the repo-root `.data/` layout: `.data/jobs/<id>/`, `.data/threads/`, `.data/decisions/`. Jobs run with `cwd` = the project's repo root, and `PROJECT_CONFIG` points the Python backend at `userdata/projects/<name>/project.json`, so `tools/lib/config.py`'s `get_config()` reads that project's paths instead of the default `tools/config/project.json`.

### Switching projects

Every page carries the `?project=<name>` query param. Open `http://127.0.0.1:4851/?project=my-game` to scope all API calls to that project; links between pages forward it automatically. The sidebar shows the current project name and a `ProjectSelector` dropdown where you can create a new project (name + repo root) via `POST /api/projects`.

`dataDir(project)` resolves paths per project, so `.data/jobs`, `.data/threads`, etc. never collide between projects.

## Checks

```bash
npm run typecheck && npm run lint && npm test && npx next build
cd backend && PYTHONPATH=. python3 -m unittest discover -s tools/tests -t .
```

Details and current baseline: [docs/TESTING.md](docs/TESTING.md).

## Documentation

| Doc | What |
|---|---|
| [PRODUCT_VISION](docs/PRODUCT_VISION.md) | users, principles, completion levels, how Apollo differs |
| [REPOSITORY_AUDIT](docs/REPOSITORY_AUDIT.md) | the state of the code on 2026-12-18 |
| [RESEARCH](docs/RESEARCH/README.md) | tools and models, licences, hardware, scorecards |
| [ARCHITECTURE](docs/ARCHITECTURE.md) | structure, data layout, flows |
| [INTEGRATION_CONTRACT](docs/INTEGRATION_CONTRACT.md) / [PLUGIN_SDK](docs/PLUGIN_SDK.md) | providers |
| [PIPELINES](docs/PIPELINES.md) / [ASSET_QUALITY](docs/ASSET_QUALITY.md) | workflows and validation |
| [SECURITY](docs/SECURITY.md) / [TESTING](docs/TESTING.md) / [DEVELOPMENT](docs/DEVELOPMENT.md) | |
| [ROADMAP](docs/ROADMAP.md) / [KNOWN_ISSUES](docs/KNOWN_ISSUES.md) / [DECISIONS](docs/DECISIONS/README.md) | |
| [AGENT_HANDOFF](docs/AGENT_HANDOFF.md) | where work stands, for the next session |

## Adding an agent program

Add a `Runner` to `lib/runners.ts`. Run the program once with a one-word prompt and once with a prompt that
uses a tool, read its JSON lines, and write `parse` from what it really prints.