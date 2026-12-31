# Architecture

Status legend: **[built]** exists and is tested · **[in progress]** code exists, not yet verified ·
**[designed]** specified here, not started. Updated 2026-12-25 (moved onto prometheus-shadcn).

## 1. Shape

```
Browser (static Next.js export, shadcn/ui)                 apps/web
   │  same origin; session cookie + CSRF token
   ▼
FastAPI server                                            apps/server
   │  template: accounts, audit log, assistant and external agents, MCP, automation, updates
   │  prometheus/studio (feature "studio", admins only, /api/studio/*):
   │    projects.py   project folders (ADR 0008)
   │    api/          Apollo's routes   builds, play, market
   │    files.py  models.py  connected.py
   │    tools/        assistant tools; the read-only ones are also offered over MCP
   │                  (a full-control MCP token also gets every REST route: prometheus/mcp_api.py)
   │
   │  muse_studio (packages/studio-server), set up by studio/studio_host.py:
   │    projects.py  assets/  api/   library and its routes
   │    task_list.py  team.py  autopilot.py  page.py
   │
   │  hephaestus_server (packages/engine-server), set up by studio/engine_host.py:
   │    runs.py       durable runs, the heavy queue, logs
   │    commands.py / asset_runs.py   argument building and checks
   │    workflows.py  workflow files     api/   their routes
   ▼
python -m tools <domain> <cmd>   (stdlib only, its own process)    packages/pipeline
   │
   ├── tools.core: hardware, licensing, providers, assets, pipeline, engines, approvals,
   │               validation, glb, procs, locate, blender_scripts/
   └── external providers (separate processes): Blender, Godot, pixal3d.cpp, ACE-Step,
                  mflux, ComfyUI, remote APIs (opt-in)
```

The pipeline is the only place with asset logic, so the web app, the assistant, agents, scripts and
CI all do the same thing.

A **run** is a detached `tools.lib.runjob` process with `record.json`, `log` and `exit` under
`<data dir>/studio/runs/<id>/`, so it outlives the server. An asset run that something else
ended (reboot, crash, kill) is marked `lost` and queued once more as `asset resume`, unless it was
allowed to use a remote provider. Heavy runs (asset run and resume,
benchmarks, engine validation) start one at a time. The template's in-memory jobs are not used for
this.

External agents start in the last opened project's folder (`workspace.set_agent_root`).

## 2. Why this shape

- The CLI-schema contract gives the web a form for any new command, and keeps the browser from
  sending command lines.
- A stdlib-only pipeline is portable and runs without the server.
- Heavy tools live in their own environments and are called as processes: a broken model install
  cannot break the studio.
- The web app follows the template, so accounts, chat, agents and updates are not Apollo's to keep.

## 3. Data layout

```
<source_assets>/                         configurable; default ~/apollo/source-assets
  library/
    <asset-id>/                          asset-id = slug + short random suffix, stable forever
      asset.json                         AssetRecord (schema apollo.asset/1)
      v0001/
        version.json                     VersionRecord (schema apollo.version/1): the per-version manifest
        stages/<stage-id>/               one folder per stage: its outputs, log.txt, stage.json
      v0002/ ...                         a revision: parent = v0001
      exports/<engine>/<version>/        packages (GLB + asset-manifest.json + validation + LICENSES)
<data dir>/studio/runs/<run-id>/          run record, log, exit code
<data dir>/studio/projects.json          recent projects and the last opened one
<project folder>/apollo/                 project.json, .gdignore, assets/, uploads/ (ADR 0008)
```

Plain JSON files, no database: the library stays human-inspectable, diffable and portable, and
survives the web server. Writes go through write-to-temp-then-rename so a crash never leaves
half-written JSON. Concurrency: one pipeline run per asset version at a time, enforced by an
operating-system lock on a file, which the system drops when the run dies.

## 4. Main flows

### Create and run (3D prop vertical slice)
1. `asset new --name "Oak crate" --category prop --engine godot` → `asset.json`.
2. `asset run <id> --pipeline prop-3d --source procedural --recipe crate --seed 7 ...` creates
   `v0001`, writes the resolved plan into `version.json`, then the engine runs stages in order:
   `source → inspect-raw → process → validate → engine-check → package`. Stages that declare an
   approval gate (`validate` after it runs, `package` before it runs) pause the run with status
   `awaiting-approval` (exit 0, not a failure) until the human approves or rejects them in the Studio
   (`asset approve …` or the Reviews page).
3. Each stage asks the registry for its provider, runs it with a `StageContext` (own folder, inputs,
   params, log, cancel flag, timeout), records artifacts (path, kind, sha256, parents, provider,
   model, seed, licences) and its status. Gate decisions are appended to `version.json` under
   `approvals`.
4. The asset's completion level is derived from which stages passed. The package stage carries
   `marks="exported"`; a version is `exported` only when its package stage completes.
5. In the UI it is an ordinary run: live log, cancel, files.

### Resume and revise
- `asset run <id> --resume` reruns a failed or cancelled version from the first incomplete stage;
  completed stages whose output checksums still match are skipped.
- `asset revise <id> --from v0001 [changed params]` creates `v0002` with `parent: v0001`, reusing
  unchanged upstream stages by copying their recorded outputs.

### Capability discovery
`provider list --json` returns every provider with its status (installed, version, missing
pieces), its assessment for this machine (`suitable`, `reduced`, `not-installed`, `other-machine`,
`external`, `unsupported`), capabilities, requirements and licence records.

## 5. Cross-platform rules

- Paths: `pathlib` everywhere; `~` expanded; no hard-coded `/Users/...` in committed config.
- Processes: `tools.core.procs` (new session on POSIX, `CREATE_NEW_PROCESS_GROUP` + `taskkill /T` on
  Windows). Runs go through the Python wrapper `tools.lib.runjob` for the same reason.
- Program discovery: `tools.core.locate` (env override, PATH, per-OS install locations).
- Hardware: `tools.core.hardware` (sysctl / procfs / Win32 API; nvidia-smi, rocm-smi, WMI).
- No shell strings: every subprocess is an argv list.

## 6. Engines

An engine is a first-class export target declared in `packages/apollo/src/apollo_games/engines.py` (`Engine` dataclass,
lazy registry `get()`). Each engine declares its import-check capability, a verdict function that turns the
provider's import report into a validation report, and whether a missing import-check provider is optional.

- **Godot 4** (first target): GLB; import verified headless (`godot --headless --import` on a
  scratch project, then a GDScript that loads the scene and reports meshes and bounds).
- **Unreal Engine 5** (second): GLB through Interchange or FBX; import checks through the editor's
  Python/commandlets. Provider detection exists in design only; see `docs/ROADMAP.md`.
- **Unity 6**: GLB through headless Unity batch mode (`-batchmode -quit -nographics` with an editor
  import script). Provider detection exists in design only; set `APOLLO_UNITY` to the editor binary.
- **Generic**: plain GLB export, no engine import check, just package with a manifest.

The pipeline tail (import check → verdict → package) is built by `engines.engine_tail_stages()`, so the same
pipeline definition targets any registered engine. The engine-check stage carries `marks="engine-verified"`;
the package stage carries `marks="exported"`.

### Approval gates (human-in-the-loop)

A stage can declare `approval="before"` or `approval="after"` (defined in `packages/hephaestus/src/hephaestus/approvals.py`,
states `pending / approved / rejected`, recorded under `approvals` in `version.json`):

- `before`: the run pauses with status `awaiting-approval` (exit 0, not a failure) before the stage starts;
  dependants cannot begin until the gate is approved.
- `after`: the stage runs and records outputs, then the run pauses `awaiting-approval` so a human reviews
  the outputs before dependants start.
- Rejected: the stage is marked `rejected` and the version stops; earlier versions are untouched.

In the Studio, approving the last waiting gate resumes the run; on the command line it does not.

CLI: `asset approve <id> <version> <stage> --approve|--reject [--note]` records a decision; `asset approvals
[--asset <id>|--all] [--version] [--json]` lists pending gates; `asset resume` continues once every pending
gate is decided. The Studio exposes the same flow at the Reviews page and on each asset page's stage timeline.
