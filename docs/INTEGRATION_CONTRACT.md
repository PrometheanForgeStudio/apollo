# Integration contract

How Apollo talks to a tool, model or service. Code: `packages/pipeline/tools/core/providers/` (`contract.py`, `assessment.py`, `registry.py`).
Status: contract **[in progress]**: types written, exercised by contract tests
(`tools.tests.test_provider_contract`, 15 tests) and pipeline engine tests
(`tools.tests.test_pipeline`, 21 tests). Not yet exercised end to end with real tools.
The `comfyui` provider implements the SECURITY.md §5 hardening (pinned workflow templates,
pinned custom nodes only, safetensors/GGUF models only) and is unit-tested
(`tools.tests.test_comfyui`, 17 tests).

## 1. Concepts

| Term | Meaning |
|---|---|
| **Provider** | Something that can perform one or more capabilities: Blender, Godot, the Pixal3D engine, ComfyUI with a workflow, a remote API |
| **Capability** | A named operation with typed inputs and outputs, e.g. `mesh.generate.from-image` |
| **Artifact kind** | A file type with meaning: `mesh.glb`, `image.png`, `audio.wav`, `report.json` |
| **Stage** | One step of a pipeline, bound to a capability and (at run time) a provider |

The core depends only on capabilities. A pipeline says "this stage needs `mesh.process`"; the
registry lists which providers can do it; the user or the pipeline default picks one.

## 2. Capability ids (initial set)

| Id | Inputs → outputs |
|---|---|
| `source.import` | path, licence declaration → `source` (any kind) |
| `mesh.generate.procedural` | recipe, seed, height → `mesh` (`mesh.glb`) |
| `mesh.generate.from-image` | `image` (`image.png`), seed → `mesh` (`mesh.glb`) |
| `mesh.generate.from-text` | prompt, seed → `mesh` *(remote providers only so far)* |
| `mesh.compile.from-text` | `source` (a compiler's own text format, e.g. `.kiln.yaml`), name → `mesh`, `manifest` (provider `kiln3d`) |
| `image.compile.from-text` | `source` (`.sprite.yaml` / `.model.yaml`), name → `image` sprite sheet, `manifest` (provider `pagan`, verified 2026-12-19) |
| `audio.compile.from-text` | `source` (`.sfx.yaml` / `.song.yaml`), name → `audio` (`audio.wav`/`audio.ogg`), `manifest` (provider `segan`, verified 2026-12-19) |
| `mesh.inspect` | `mesh` → `report` (`report.json`) |
| `mesh.process` | `mesh`, budget, target height, join, UVs → `mesh`, `report` |
| `mesh.rig` | `mesh` → `mesh` (rigged glTF/GLB with a skeleton and skin weights), `report` *(Blender Rigify)* |
| `engine.import-check.godot` | `mesh` → `report` |
| `engine.import-check.unreal` | `mesh` → `report` *(designed)* |
| `image.generate` | prompt, seed, size → `image` *(designed)* |
| `image.remove-background` | `image` → `image` *(designed)* |
| `audio.generate.music` / `audio.generate.sfx` | prompt, duration, seed → `audio` *(designed)* |
| `audio.process` | `audio`, loudness target, trim, loop → `audio`, `report` *(designed)* |

New ids are added in this table first. Names are `domain.verb[.qualifier]`.

## 2a. Provider → capability map (Milestone D)

| Provider | Capability | Kind | Status |
|---|---|---|---|
| `blender-procedural` | `mesh.generate.procedural` | blender | installed |
| `kiln3d` | `mesh.compile.from-text` | local-process | installed |
| `pagan` | `image.compile.from-text` | local-process | installed |
| `segan` | `audio.compile.from-text` | local-process | installed |
| `pixal3d` | `mesh.generate.from-image` | local-process | not-installed until `tools.core.pixal3d_setup` has run (9.3 GB weights) |
| `mflux-flux2` | `image.generate` | python-worker | not-installed (MLX venv) |
| `birefnet` | `image.remove-background` | python-worker | not-installed (MLX venv) |
| `blender-rigify` | `mesh.rig` | blender | installed |
| `trellis-cpp` (TRELLIS.2) | `mesh.generate.from-image` | local process | not-installed (engine + 6.9 GB weights beside Pixal3D's) |
| `2d` | `image.pack.atlas`, `image.check.2d` | local-process | not-installed (Pillow) |
| `ace-step` | `audio.generate.music` | python-worker | not-installed (weights) |
| `ffmpeg-audio` | `audio.process` | local-process | not-installed (ffmpeg) |
| `unreal-import` | `engine.import-check.unreal` | engine | not-installed (Unreal) |
| `comfyui` | `image.generate` | http | not-installed (server, localhost-only) |
| `meshy` | `mesh.generate.from-image` | remote | not-configured (opt-in, MESHY_API_KEY) |

## 3. The provider interface

```python
class Provider(abc.ABC):
    id: str                       # stable, kebab-case: "blender-process"
    name: str
    kind: str                     # local-process | python-worker | blender | engine | http | comfyui | mcp | remote
    homepage: str
    capabilities: list[Capability]
    requirements: Requirements    # OS, accelerators, memory, disk, network, uploads, cost, evidence
    licences: list[LicenceRecord] # one per component (tool code, each model's weights)
    remote: bool = False          # True: never runs without per-run opt-in

    def detect(self) -> ProviderStatus      # installed? version? location? what is missing?
    def run(self, ctx: StageContext) -> StageOutput
```

### `detect()`
Fast (< 2 s), no side effects, no network unless the provider *is* a network service (then a
health request to the configured URL only). Reports `missing` items a user can act on
("weights not found at …", "binary not built").

### `run(ctx)`
- Writes only inside `ctx.work_dir`. Reads only `ctx.inputs` and its own installation.
- Appends tool output to `ctx.log`.
- Uses `tools.core.procs.run(...)` for subprocesses, passing `ctx.cancelled` and `ctx.timeout_s`, so
  cancel and timeout kill the whole process tree on every OS.
- Returns `StageOutput(artifacts, kinds, metadata, model, seed, licences)`. Extra licence records
  cover anything the run used beyond the provider's own declared components (e.g. the model a
  ComfyUI workflow loaded).
- Raises with a message a user can act on. Never returns partial success as success.

### Requirements and assessment
`assess(provider, hardware, status)` gives one of:

| Level | Rule |
|---|---|
| `unsupported` | any licence record is `non-commercial` or `territory-restricted` |
| `external` | `remote = True` (always shown with data flow and cost) |
| `other-machine` | OS, accelerator, memory or GPU-memory minimum not met |
| `not-installed` | would run here, `detect()` says it is not installed |
| `reduced` | installed, but below `recommended_memory_gb` |
| `suitable` | otherwise |

Memory numbers must cite `evidence` (a measured run, or the upstream documentation). File size of
weights is not used as a proxy for peak memory.

## 4. Lifecycle

```
declared (code) ─► registered (default_registry / APOLLO_PLUGINS)
   ─► detected (status) ─► assessed (for this machine) ─► selected (by pipeline/user)
   ─► run (StageContext) ─► recorded (artifacts + provenance in version.json)
```

Install is outside the contract on purpose: Apollo shows what is missing and the provider's own
install instructions, and asks before any download (see `docs/SECURITY.md`). A provider may offer
an `install_hint` in its `ProviderStatus.message`.

## 5. Integration mechanisms

| Mechanism | How | Example |
|---|---|---|
| Local process / CLI | `procs.run([...])` | Godot, gltfpack |
| Blender | `blender -b --factory-startup --python <script> -- '<json args>'` | `blender-process` |
| Python worker in its own venv | `procs.run([venv_python, script, ...])` | BiRefNet, ACE-Step |
| HTTP API | stdlib `urllib`, localhost by default | trellis.cpp server, ComfyUI |
| ComfyUI | POST `/prompt` with a pinned API-format workflow, poll `/history/<id>`, fetch `/view` | *(designed)* |
| MCP | for **agents** (Claude Code etc. load MCP servers themselves); not the pipeline engine's transport | Blender MCP, Meshy remote MCP |
| Remote API | adapter with `remote = True`, credentials from the OS keychain/env, per-run opt-in | Meshy *(designed)* |

## 6. Artifact record (written by the engine, not the provider)

```json
{
  "name": "mesh", "kind": "mesh.glb",
  "path": "stages/process/model.glb", "sha256": "…", "bytes": 123456,
  "stage": "process", "provider": "blender-process", "provider_version": "5.3.0",
  "model": null, "seed": null,
  "parents": ["source:mesh"],
  "licence": {"classification": "not-applicable", "blocked": false, "conditions": [], "components": [...]},
  "created_at": "2026-12-18T17:00:00Z"
}
```

An artifact's licence is the combination (worst classification) of its own provider's records,
the run's extra records, and every parent artifact's licence.

## 7. Versioning the contract

The contract version is `apollo.provider/1`. Breaking changes bump it and keep an adapter for the
previous version for one minor release. Manifests carry their own schema ids (`apollo.asset/1`,
`apollo.version/1`).
