# Pipelines

A pipeline is an explicit, ordered DAG of stages with declared inputs, outputs and dependencies.
Code: `backend/tools/core/pipeline.py` **[designed]**, definitions in `backend/tools/core/pipelines/`.

## 1. Stage contract

```python
Stage(
    id="process",                       # unique in the pipeline
    capability="mesh.process",          # what it needs; the registry supplies providers
    provider="blender-process",         # default provider; overridable per run
    inputs={"mesh": "source:mesh"},     # name -> "<stage>:<artifact>" from an earlier stage
    params={"max_triangles": 20000},    # defaults; overridable per run; recorded resolved
    idempotent=True,                    # safe to retry automatically
    retries=0,                          # automatic retries (only if idempotent)
    timeout_s=None,                     # None = no limit (generation); set for checks
    approval=None,                      # e.g. "remote" or "download": needs explicit consent
    optional=False,                     # True: a failure is recorded as a warning, run continues
    when=None,                          # condition on params, e.g. lambda p: p["engine"] == "godot"
)
```

Engine behaviour:
- Validates the DAG before running: unique ids, inputs refer to earlier stages, no cycles,
  every capability has the chosen provider, the provider's assessment is not `unsupported`/`other-machine`.
- Writes the fully resolved plan (stages, providers, versions, params, seed) into `version.json`
  **before** running, so the plan can be inspected and approved, and the run reproduced.
- Runs stages in topological order (sequentially in v1; one heavy job per machine through the
  existing heavy lane).
- Persists each stage's state (`pending → running → completed | failed | skipped | cancelled`) with
  timings, provider version, log path and artifacts after every transition (atomic writes).
- Cancel: SIGTERM/SIGINT/SIGBREAK sets a flag; the running subprocess tree is killed; the stage and
  version are marked `cancelled`.
- Resume: completed stages whose artifacts still exist with matching sha256 are skipped.
- Retries: only for `idempotent=True` stages; non-idempotent stages (remote paid generation) never retry
  automatically.
- A failed stage stops dependants; the version is `failed`; earlier versions are untouched.

### Approval gates

A stage can declare `approval="before"` or `approval="after"` to pause the run for a human decision,
recorded in `version.json` under `approvals` (one entry per gate: `stage_id`, `when`, `state`:
`pending | approved | rejected`, plus an optional `note` and `at` timestamp).

- `approval="before"`: the run pauses with status `awaiting-approval` (exit 0, **not** a failure) before
  the stage starts. Dependent stages cannot begin until the gate is approved.
- `approval="after"`: the stage runs and records its outputs, then the run pauses with
  `awaiting-approval` so a human can review the outputs before dependants start.
- A rejected gate marks the stage `rejected` and stops the version; earlier versions are untouched.
- `asset approve <id> <version> <stage> --approve|--reject [--note]` records the decision; `asset resume`
  continues once every pending gate is decided. `asset approvals [--asset|--all] [--json]` lists pending gates.

Approval is a checkpoint, not a veto on rework: a rejected gate can be reconsidered in a new version,
which is a fresh record (revisions are new versions, never overwrites).

## 2. Pipeline: `prop-3d` (first vertical slice)

For static props for Godot (Unreal later). Source is pluggable. The engine tail (import check → verdict →
package) is built from the engine registry (`backend/tools/core/engines.py`), so the same pipeline
definition targets Godot, Unreal or a generic GLB export without code changes.

```
source ──► inspect-raw ──► process ──► validate ─┐
 (one of:                  (Blender)   (profile)  │
  procedural / from-image /                       │ approve (after)
  import)                                         ▼
                                                engine-check ──► package ─┐
                                        (Godot / Unreal / Unity import          │ approve (before)
                                         + load check)                  ▼
                                                                    exported
```

| Stage | Capability | Default provider | Notes |
|---|---|---|---|
| `source` | `mesh.generate.procedural` / `mesh.generate.from-image` / `source.import` | `blender-procedural` / `assetfurnace-pixal3d` / `file-import` | chosen with `--source`; `approval="after"` |
| `inspect-raw` | `mesh.inspect` | `gltf-inspect` | records the raw state for comparison |
| `process` | `mesh.process` | `blender-process` | apply transforms, join, merge by distance, consistent normals, remove loose geometry, decimate to budget, UVs if missing, scale to target height, origin at bottom centre |
| `validate` | (engine-internal) | `prop-3d` profile | see `docs/ASSET_QUALITY.md`; error-severity failures fail the run; `approval="after"` |
| `engine-check` | `engine.import-check.<engine>` | `<engine>-import` | headless import check for the chosen engine (Godot, Unreal or Unity). Optional if the engine is not installed (recorded as skipped, level stays `validated`) |
| `package` | (engine-internal) | — | writes `exports/<engine>/vNNNN/`; `approval="before"` |

Parameters: `name`, `target_height_m`, `max_triangles` (default 20,000), `engine` (`godot`, `unreal`, `unity` or `generic`),
`seed`, plus source-specific (`recipe`; `image`; `path`, `licence`).

### Package layout (Godot)

```
exports/godot/v0001/<slug>/
  <slug>.glb
  <slug>.asset-manifest.json      the version manifest with export info
  validation.json                 the full validation report
  LICENSES.md                     every component's licence, conditions and attributions
```

Copying into a game repo is a separate, explicit action (`asset export --to <dir>`), never automatic.

## 3. Planned pipelines

| Pipeline | Stages (summary) | Status |
|---|---|---|
| `prop-3d` | above | **[in progress]** |
| `prop-3d-from-brief` | brief → concept image (`image.generate`) → background removal → `prop-3d` with `from-image` | [designed] |
| `character-3d` | concept → mesh → process (skin-safe) → auto-rig → skin-weight checks → animation → engine check | [designed]; rigging/motion providers chosen in `docs/RESEARCH/TOOLS_AND_MODELS.md` |
| `sprite-2d` | prompt → image → background removal → pixelise/palette (optional) → slice/atlas → metadata | [designed] |
| `texture-pbr` | prompt → tileable albedo → seam fix → derived normal/height/roughness → checks | [designed] |
| `sfx` / `music` | prompt → generate → decode/integrity → trim → loudness normalise → loop check (loops only) → OGG/WAV | [designed] |
| `vfx-godot` | brief → particle scene / shader → headless compile/load check in Godot | [designed] |

## 4. Profiles, not one pipeline for everything

Profiles change defaults and checks without new code: `prop-small` (≤ 5k tris, 1k textures),
`prop-hero` (≤ 50k, 2k), `environment-piece` (modular grid snap check). A profile is data in
`backend/tools/core/profiles.py`.

## 5. Agents and pipelines

Agents may *plan* (choose pipeline, provider, params) and call `asset run`, which is a normal
job with a recorded plan. Consequential steps (remote providers, downloads, writing into a game
repo) require an approval the human gives in the Studio (`studio ask`). Agents do not bypass stages.
