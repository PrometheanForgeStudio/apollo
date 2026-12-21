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
npm install
# Point at a game repository (optional for the asset library; required for validate godot/unreal):
echo 'STUDIO_REPO_ROOT=/path/to/game-repo' > .env.local          # macOS/Linux
# Windows PowerShell:  Set-Content .env.local 'STUDIO_REPO_ROOT=C:\path\to\game-repo'
npm run dev                                                       # http://127.0.0.1:4851
```

First visit opens `/setup`: it scans the machine (hardware + provider readiness), lets you point at your game repository root (`~/…` expanded, must exist and be a directory), creates the project, then links to the assets library. Nothing is downloaded without your say-so.

Backend directly:

```bash
cd backend
PYTHONPATH=. python3 -m tools --help          # macOS/Linux
# Windows: $env:PYTHONPATH="."; py -3 -m tools --help
PYTHONPATH=. python3 -m tools hardware        # what this machine is
PYTHONPATH=. python3 -m tools provider list   # what can run here
PYTHONPATH=. python3 -m tools pipeline plan prop-3d --param source=procedural --param recipe=crate
PYTHONPATH=. python3 -m tools asset new "Oak crate" --category prop --engine godot
PYTHONPATH=. python3 -m tools asset run <id> --pipeline prop-3d --param recipe=crate
PYTHONPATH=. python3 -m tools asset show <id>            # versions, stages, validation, licences
PYTHONPATH=. python3 -m tools asset resume <id> v0001    # continue a failed/cancelled/interrupted version
PYTHONPATH=. python3 -m tools asset export <id> --to ~/game/assets/props   # never overwrites
# Try things without touching the real library:
APOLLO_LIBRARY=/tmp/apollo-lib PYTHONPATH=. python3 -m tools asset list
```

## 3. Configuration

| Variable | Purpose | Default |
|---|---|---|
| `STUDIO_REPO_ROOT` | game repository for the default project | none |
| `STUDIO_PYTHON` | Python used for `python -m tools` | `python3` (`python` on Windows, planned) |
| `PORT` | web port | 4851 |
| `APOLLO_LIBRARY` | asset library folder (also honoured by the web app, which asks the Python tools) | `<source_assets>/library` from `backend/tools/config/project.json` (`~/apollo/source-assets/library`) |
| `APOLLO_BLENDER`, `APOLLO_GODOT` | explicit program paths | auto-detected |
| `APOLLO_ASSETFURNACE_DIR`, `APOLLO_ACESTEP_DIR` | provider checkouts | `~/assetfurnace`, `~/ACE-Step-1.5` |
| `APOLLO_PLUGINS` | extra providers, `module:Class,...` | none |
| `STUDIO_TOKEN`, `STUDIO_HOSTS` | remote access over a private network | off |

## 4. Repository map

```
app/                 Next.js pages and API routes
components/          UI components (shadcn/ui in components/ui)
lib/                 shared TS; lib/server/* is server-only
backend/tools/       python -m tools
  lib/               CLI, schema, config, licence deny-list
  core/              studio core: hardware, licensing, providers, assets, pipeline, validation
  validate/ studio/ manifest/ test/   existing domains
  tests/             Python tests
docs/                all documentation (start at docs/AGENT_HANDOFF.md)
tests/               vitest
```

## 5. Workflow

1. Read `docs/AGENT_HANDOFF.md` and pick the next task in `docs/ROADMAP.md`.
2. Branch from `main`: `feat/<short-name>` / `fix/<short-name>`. One task per branch.
3. Keep changes small and verifiable; update docs in the same change.
4. Run the checks in `docs/TESTING.md`. All must pass (or a failure is recorded in `docs/KNOWN_ISSUES.md` with a reason).
5. If the change touches the UI, open the affected page in a real browser tab against the dev server (`npm run dev`, `http://127.0.0.1:4851`) and screenshot each state that must be correct (loaded, empty, error, loaded-with-data). Verify with `tab.waitForText`/`waitForUrl` then `tab.screenshot`, and read the saved image back with `read <path>?q=<question>` to confirm what the page shows.
6. Update `CHANGELOG.md` and `docs/AGENT_HANDOFF.md`.
7. Commit messages: imperative summary line, body explaining why.

### Parallel agents
Use git worktrees (`git worktree add ../apollo-<task> -b feat/<task>`) only when tasks touch
disjoint areas (e.g. a new provider vs. a UI page). Ownership by directory: `backend/tools/core/providers/<x>.py`
for provider work, `app/assets/*` + `components/asset-*` for library UI, `backend/tools/core/pipeline.py`
for the engine (single owner at a time).

## 6. Definition of done

- Behaviour implemented and exercised: a test, or a recorded real run for provider work.
- typecheck, lint (no new errors), vitest, Python tests pass.
- UI changes verified in a real browser tab: each affected page loads, each required state (loaded / empty / error / loaded-with-data) is reached via `waitFor*` and captured with `tab.screenshot`, and the image is read back to confirm content.
- Docs updated (architecture/contract/pipelines/quality as relevant), CHANGELOG and handoff updated.
- No claim in docs or UI that is not backed by a test, a recorded run, or a screenshot.

## 6b. Browser (screenshot) verification for UI changes

```js
const tab = await browser.open({
  name: "apollo-<page>",
  url: "http://127.0.0.1:4851/<page>",
  headed: true,
  viewport: { width: 1280, height: 800 },
});
await tab.waitForUrl("<page>");
await tab.waitForText("<expected text>");
const shot = await tab.screenshot({ fullPage: true, silent: true });
console.log(shot);          // local image path
// read it back: read(shot + "?q=<what to confirm>")
await tab.close({ name: "apollo-<page>" });
```

- Dev server port: `PORT` env (default `4851`); a stale `next dev` may already be running — check `.next/dev/logs/next-development.log` or `curl http://127.0.0.1:4851/library`.
- `app: "relay"` borrows the user's own Chrome; `persist: true` leaves the tab open for the user after the session.
- `tab.screenshot({ selector: "…" })` captures one region; `fullPage: true` the whole page.

## 7. Evaluating new tools, skills and MCP servers

Before adding one: record it in `docs/RESEARCH/TOOLS_AND_MODELS.md` with source, licence (code,
weights, outputs), OS/hardware support, maintenance evidence and the weighted score. Prefer
existing project conventions over new frameworks. MCP servers are for agents; the pipeline engine
uses provider adapters.
