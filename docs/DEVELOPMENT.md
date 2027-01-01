# Development

## 1. Requirements

| | Minimum | Notes |
|---|---|---|
| OS | Windows 10/11, Linux (glibc), macOS 13+ | The core is OS-neutral; providers declare their own OS support |
| Node.js | 20 LTS+ (tested on 26.14) | |
| Python | 3.11+ (tested on 3.15.3) | backend is stdlib-only: no `pip install` needed for the core |
| Optional tools | Blender 4.2+ (tested 5.3.0), Godot 4.3+ (tested 4.7.2), ffmpeg | found automatically, or via `APOLLO_BLENDER`, `APOLLO_GODOT` |

## 2. Setup

```bash
git clone <repo> apollo && cd apollo
pnpm install
pnpm dev   # both: web on http://localhost:3000, API on :8420
```

The first visit creates the admin account. Open your game's folder with the project button in the header.

Two parts are plugins, which the app installs on its first start:
[hephaestus](https://github.com/PrometheanForgeStudio/hephaestus), the engine, and
[muse](https://github.com/PrometheanForgeStudio/muse), what creative apps share. Tests,
`pnpm gen:api`, and the command line before that first start use checkouts of the same versions:

```bash
python3 scripts/plugins.py    # clones the tags pinned in app.json into .plugins/
```

`APOLLO_ENGINE=<folder>` and `APOLLO_MUSE=<folder>` use checkouts of yours in their place. To run
the app on them, start the server with `--plugin <folder>`. Paths in these docs that start with
`hephaestus/`, `muse/` or `muse_studio/` are in those repositories.

The pipeline on its own:

```bash
cd packages/pipeline
python3 -m tools --help               # Windows: py -3 -m tools --help
python3 -m tools asset new "Oak crate" --category prop --engine godot
python3 -m tools asset run <id> --pipeline prop-3d --param recipe=crate
python3 -m tools asset show <id>
python3 -m tools asset resume <id> v0001
python3 -m tools asset export <id> --to ~/game/assets/props   # never overwrites
# Try things without touching the real library:
APOLLO_LIBRARY=/tmp/apollo-lib python3 -m tools asset list
```

`STUDIO_REPO_ROOT` (environment, or `.env.local` at the repository root) is required by the
pipeline for commands that read the game repository.

## 3. Configuration

| Variable | Purpose | Default |
|---|---|---|
| `APOLLO_DATA_DIR`, `APOLLO_HOST`, `APOLLO_PORT`, `APOLLO_WEB_DIR` | server | `~/.local/share/apollo`, `127.0.0.1`, `8420`, built-in |
| `STUDIO_REPO_ROOT` | game repository of the default project, until one is saved in Settings | none |
| `APOLLO_LIBRARY` | asset library of the default project | `<source_assets>/library` |
| `APOLLO_PIPELINE_DIR`, `APOLLO_PIPELINE_PYTHON` | where the pipeline is and what runs it | `packages/pipeline`, the server's own Python |
| `APOLLO_BLENDER`, `APOLLO_GODOT` | explicit program paths | auto-detected |
| `APOLLO_PIXAL3D_DIR`, `APOLLO_ACESTEP_DIR` | provider checkouts | `~/apollo/engines/pixal3d.cpp`, `~/ACE-Step-1.5` |
| `PIXAL3D_CMAKE_FLAGS` | extra CMake flags for `python -m tools.core.pixal3d_setup` | none |
| `APOLLO_PLUGINS` | extra providers, `module:Class,...` | none |

`source_assets` and the other folders are set in `packages/pipeline/tools/config/project.json`.

## 4. Repository map

```
apps/web/            pages in app/(app), Apollo's components in components/studio, lib/studio
apps/server/         src/prometheus (template) and src/prometheus/studio (Apollo); tests/
packages/pipeline/   tools/ (python -m tools) and its tests
packages/apollo      games
scripts/plugins.py   the plugins' checkouts, in .plugins/
packages/ui, api-client, eslint-config, typescript-config    template packages
docs/                all documentation (start at docs/AGENT_HANDOFF.md)
```

To take template changes: from a prometheus-shadcn checkout, `pnpm update-app <this folder>`.
Apollo's edits to template files are small: `features/{index,types}.ts`, `site-header.tsx`,
`workspace.py`, `assistant/external.py`, `app.json`, `Dockerfile`, `ci.yml`.

## 5. Workflow

1. Read `docs/AGENT_HANDOFF.md` and pick the next task in `docs/ROADMAP.md`.
2. Branch from `main`: `feat/<short-name>` / `fix/<short-name>`. One task per branch.
3. Keep changes small and verifiable; update docs in the same change.
4. Run the checks in `docs/TESTING.md`. All must pass (or a failure is recorded in `docs/KNOWN_ISSUES.md` with a reason).
5. If the change touches the UI, open the affected page in a real browser tab against the dev server (`pnpm dev`, `http://localhost:3000`) and screenshot each state that must be correct (loaded, empty, error, loaded-with-data). Verify with `tab.waitForText`/`waitForUrl` then `tab.screenshot`, and read the saved image back with `read <path>?q=<question>` to confirm what the page shows.
6. Update `CHANGELOG.md` and `docs/AGENT_HANDOFF.md`.
7. Commit messages: imperative summary line, body explaining why.

### Parallel agents
Use git worktrees (`git worktree add ../apollo-<task> -b feat/<task>`) only when tasks touch
disjoint areas (e.g. a new provider vs. a UI page). Ownership by directory: `muse/models/<x>/` (or `providers/<x>.py`)
for provider work, `apps/web/app/(app)/assets` + `components/studio` for library UI, `hephaestus/pipeline/` in the engine's repository
for the engine (single owner at a time).

## 6. Definition of done

- Behaviour implemented and exercised: a test, or a recorded real run for provider work.
- typecheck, build, ruff, pytest and the pipeline tests pass.
- UI changes verified in a real browser tab: each affected page loads, each required state (loaded / empty / error / loaded-with-data) is reached via `waitFor*` and captured with `tab.screenshot`, and the image is read back to confirm content.
- Docs updated (architecture/contract/pipelines/quality as relevant), CHANGELOG and handoff updated.
- No claim in docs or UI that is not backed by a test, a recorded run, or a screenshot.

## 7. Evaluating new tools, skills and MCP servers

Before adding one: note its source, licence (code,
weights, outputs), OS/hardware support and maintenance evidence in the pull request that adds it. Prefer
existing project conventions over new frameworks. MCP servers are for agents; the pipeline engine
uses provider adapters.
