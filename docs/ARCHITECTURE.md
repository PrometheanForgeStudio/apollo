# Architecture

Status legend: **[built]** exists and is tested · **[in progress]** code exists, not yet verified ·
**[designed]** specified here, not started. Updated 2026-12-18 (session 3).

## 1. Shape

```
Browser (Next.js pages, shadcn/ui)
   │  same-origin HTTP only (proxy.ts: localhost / token-gated remote)
   ▼
Next.js server (app/api/*, lib/server/*)                      [built]
   │  - draws forms from the CLI schema, builds argv (never runs a browser-sent command line)
   │  - starts jobs, streams logs, serves files from allowed roots, drives agent programs
   ▼
python -m tools <domain> <cmd>    (backend/tools, stdlib only)  [built: manifest, test, validate, studio, hardware, provider, pipeline, asset]
   │
   ├── tools.core  ── the studio core                          [built; tested on macOS arm64]
   │     hardware.py      machine probe (OS, CPU, RAM, GPUs, disk)
   │     licensing.py     LicenceRecord, classifications, combination rules
   │     providers/       contract + registry + built-in providers
   │     assets.py        asset library, versions, artifacts, manifests     [built]
   │     pipeline.py      stage DAG engine, persistent run state            [built]
   │     engines.py       engine registry (Godot / Unreal / generic) and the shared engine tail (import check → verdict → package) [built]
   │     approvals.py     approval gate state machine (pending / approved / rejected) [built]
   │     validation.py    checks, reports, profiles (prop-3d, godot import) [built]
   │     pipelines.py     pipeline definitions (prop-3d, character-3d) + package stage [built]
   │     glb.py           stdlib GLB reader used by validators
   │     procs.py         cross-platform subprocess with timeout/cancel/tree-kill
   │     locate.py        find Blender/Godot/... on Windows, Linux, macOS
   │     blender_scripts/ scripts Blender runs headless
   │
   └── external providers (separate processes, own environments)
         Blender (headless) · Godot (headless) · AssetFurnace venv (Pixal3D C++/GGML)
         ACE-Step venv · mflux/MLX · ComfyUI (HTTP) · remote APIs (opt-in)
```

The Python backend is the single place where asset logic lives, so the same operations are
available to the UI (as jobs), to agents (through `python -m tools` and `studio run`), and to
scripts and CI.

## 2. Why this shape (summary of ADR-0001)

- The existing CLI-schema contract already gives the UI forms for any new command, and keeps the
  browser from sending command lines. Extending it costs little and keeps one source of truth.
- Stdlib-only Python is portable to Windows, Linux and macOS with no install step beyond Python.
- Heavy tools live in their own environments (venvs, apps) and are called as processes. A broken
  model install cannot break the studio, and providers with conflicting dependencies can coexist.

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
.data/jobs/<job-id>/                     job record, log, exit code (local, gitignored)       [built]
userdata/projects/<name>/                named projects                                       [built]
```

Plain JSON files, no database: the library stays human-inspectable, diffable and portable, and
survives the web server. Writes go through write-to-temp-then-rename so a crash never leaves
half-written JSON. Concurrency: one pipeline run per asset version at a time, enforced by a lock
file created with exclusive-create.

## 4. Main flows

### Create and run (3D prop vertical slice)
1. `asset new --name "Oak crate" --category prop --engine godot` → `asset.json`.
2. `asset run <id> --pipeline prop-3d --source procedural --recipe crate --seed 7 ...` creates
   `v0001`, writes the resolved plan into `version.json`, then the engine runs stages in order:
   `source → inspect-raw → process → validate → engine-check → package`. Stages that declare an
   approval gate (`validate` after it runs, `package` before it runs) pause the run with status
   `awaiting-approval` (exit 0, not a failure) until the human approves or rejects them in the Studio
   (`asset approve …` or `/approvals`).
3. Each stage asks the registry for its provider, runs it with a `StageContext` (own folder, inputs,
   params, log, cancel flag, timeout), records artifacts (path, kind, sha256, parents, provider,
   model, seed, licences) and its status. Gate decisions are appended to `version.json` under
   `approvals`.
4. The asset's completion level is derived from which stages passed. The package stage carries
   `marks="exported"`; a version is `exported` only when its package stage completes.
5. In the UI the run is an ordinary job: live log, cancel, files.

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
  Windows). The Next.js job launcher moves from `/bin/sh -c` to a Python wrapper for the same reason.
- Program discovery: `tools.core.locate` (env override, PATH, per-OS install locations).
- Hardware: `tools.core.hardware` (sysctl / procfs / Win32 API; nvidia-smi, rocm-smi, WMI).
- No shell strings: every subprocess is an argv list.

## 6. Engines

An engine is a first-class export target declared in `backend/tools/core/engines.py` (`Engine` dataclass,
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

A stage can declare `approval="before"` or `approval="after"` (defined in `backend/tools/core/approvals.py`,
states `pending / approved / rejected`, recorded under `approvals` in `version.json`):

- `before`: the run pauses with status `awaiting-approval` (exit 0, not a failure) before the stage starts;
  dependants cannot begin until the gate is approved.
- `after`: the stage runs and records outputs, then the run pauses `awaiting-approval` so a human reviews
  the outputs before dependants start.
- Rejected: the stage is marked `rejected` and the version stops; earlier versions are untouched.

CLI: `asset approve <id> <version> <stage> --approve|--reject [--note]` records a decision; `asset approvals
[--asset <id>|--all] [--version] [--json]` lists pending gates; `asset resume` continues once every pending
gate is decided. The Studio exposes the same flow at `/approvals` and on each asset page's stage timeline.


## 7. What stays as it was

Agents (`lib/runners.ts`), threads, the permission bridge, the connected-tools page, `validate godot`
and `validate unreal`, and projects. The Create page stops offering commands that do not exist in
this backend (see `docs/KNOWN_ISSUES.md`).
