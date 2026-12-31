# Pipelines

A pipeline is an explicit, ordered DAG of stages with declared inputs, outputs and dependencies.
Code: `packages/hephaestus/src/hephaestus/pipeline/` **[designed]**, definitions in `packages/muse/src/muse/pipelines/`.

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

### Progress and time estimates

While the Studio runs a pipeline, the run writes `progress.json` into its job folder about once a
second (`packages/hephaestus/src/hephaestus/progress.py`); the server shows it and never guesses its own. It holds the stage
and how many the run has, what the tool's log says (`Provider.progress`: Pixal3D and TRELLIS.2 parts
and steps, FLUX sampler steps) and an estimate.

The bar follows the tool where it reports steps (`ENGINE_PARTS` holds rough shares for the engine's
parts), and the usual time where it does not.

The estimate is the median of the latest 20 `seconds` of each stage in the library's `version.json`
files, matched by stage and tool, then by tool. It is left out when a stage still to run has never run
there, and replaced by "taking longer than usual" once a stage is well past its median. It stops at the
next approval gate. When the tool's own time for the part it is on is longer than that, the estimate
becomes "at least" that. It is a guide only: mesh generation time varies several-fold with the object, and
versions made on another machine count if the library is shared. Queued runs get no estimate.

## 2. Pipeline: `prop-3d` (first vertical slice)

For static props for Godot (Unreal later). Source is pluggable. The engine tail (import check → verdict →
package) is built from the engine registry (`backend/packages/apollo/src/apollo_games/engines.py`), so the same pipeline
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
| `source` | `mesh.generate.procedural` / `mesh.generate.from-image` / `source.import` | `blender-procedural` / `pixal3d` / `file-import` | chosen with `--source`; `approval="after"`. A picture is cut out first (`cutout`, BiRefNet) when BiRefNet is installed; otherwise the engine removes the background |
| `inspect-raw` | `mesh.inspect` | `gltf-inspect` | records the raw state for comparison |
| `process` | `mesh.process` | `blender-process` | apply transforms, join, merge by distance, consistent normals, remove loose geometry, decimate to budget, UVs if missing, scale to target height, origin at bottom centre |
| `validate` | (engine-internal) | `prop-3d` profile | see `docs/ASSET_QUALITY.md`; error-severity failures fail the run; `approval="after"` |
| `engine-check` | `engine.import-check.<engine>` | `<engine>-import` | headless import check for the chosen engine (Godot, Unreal or Unity). Optional if the engine is not installed (recorded as skipped, level stays `validated`) |
| `package` | (engine-internal) | — | writes `exports/<engine>/vNNNN/`; `approval="before"` |

Parameters: `name`, `lods` (0 to 3), `texture_format` (`keep` or `webp`), `target_height_m`, `max_triangles` (empty: the top of the asset's detail tier range in `quality.py`, else 20,000), `engine` (`godot`, `unreal`, `unity` or `generic`),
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

## 2b. Pipeline: `prop-sheet-3d`

Several props from one picture: `reference → cutout → source → props → validate → package`
(or `source.import` of a GLB that already holds them).

- `props` (`mesh.split-props`, `blender-props`): separates loose parts, groups those whose front
  views touch, numbers them in reading order, then runs each through `process_mesh.py` (upright,
  box-shaped ones turned to face front,
  triangle budget, origin at the base) and `lod.py`. `target_height_m` is the tallest prop's height.
- `validate` applies the `prop-3d` profile to every prop; any failure fails the version.
- One version holds all the props, so they keep the model's licence and AI disclosure.
- Not there yet: engine import check, per-prop names, and a
  studio view of any prop but the first.

## 2c. Pipeline: `character-3d`

`source` (a GLB, or a picture through Pixal3D) → `inspect-raw` → `process` → `rig` → [`animate`] →
[`bone-names`] → `validate` → `preview` → engine check → `package`.

- `rig`: `blender-rigify` (default, scripted) or `skintokens` (learned; downloaded on Models &
  tools, and needs a humanoid standing in an A or T pose). `allow_missing`, `lids` and `ears` go to
  the auto-rigger. `from_version` rigs a version's model instead of a file.
- `motions`: preset clips by name (`idle,walk,run,jump,wave,dance`, …), SkinTokens rig only. A
  repeating move gives `<name>_loop` (in place) and `<name>_full`; Godot shows the loop as `<name>`.
  `loop`, `speed`, `take` (A or B), `stiff_fingers`, `calm`, `blink` and `no_fix` change how they
  play. The rigger, the clips and the gaits are blender-kiln's, kept in `packages/muse/src/muse/kiln/`.
- `bone_names=unity`: Unity Humanoid names for the body. Finger bones keep their names.
- `upright` is off unless asked for: fitting the tightest box tips a character with its arms out.

### `animate-3d`: motions for a rig that exists

`from_version` → `bind` (meshes hung off a bone, like eyes, become part of the skin) → `animate` →
`validate` → `preview` → engine check → `package`. Nothing is meshed or rigged again. Either
`motions` (presets, or `idle,walk` with `body=quadruped`, which also takes `period`, `stride`,
`crouch` and `lid_blink`), which are added to the clips the version has and replace those of the
same name, or `text_motions` (one description per line) through UniMate. UniMate is off until its
CC BY-NC 4.0 warning is approved on Models & tools, re-poses the rig in a T pose, and so gives a
version holding only the described clips; `text_reps` samples are made and kept beside the model.
`check kind=motion` measures the feet, floor, self-crossing and loop seam of every clip.

## 2d. Pixel Match

A model made from a picture is painted with that picture's own pixels wherever its camera can see
(`mesh.paint-from-photo`, stage `pixel-match`, right after `source`; `prop-3d`, `prop-3d-from-brief`,
`prop-sheet-3d` and `character-3d`). On by default; `pixel_match=no` skips it. The stage is left out
when the model is made elsewhere or the AI venv lacks NumPy, Pillow, SciPy or OpenCV. The picture's
lighting comes with its pixels, into the base colour. Sides the picture cannot see keep the
generator's texture.

## 2e. Front and back

`prop-3d` and `character-3d` with a picture: `back_image` (your own view from behind) or
`back_view=draw` adds `back → back-cutout`, and `source` builds from both
(`mesh.generate.from-views`, Pixal3D multi-view weights: `pixal3d_setup --multiview`). Pixel Match
then paints from both. A drawn back is a guess: check it, especially anything on one side only
(a pouch, a strap), which it can mirror or leave out.

Four views: `right_image` or `side_view=draw` (on top of a back view) adds the sides, which say how
deep the subject is. Without `left_image` the left side is the right one mirrored, so a one-sided
detail ends up on both. All views are framed at one height. Pixel Match paints from the front and
the back only: a drawn side never lines up well enough to paint.

From a brief (`prop-3d-from-brief` with `views=draw`), the concept can show the subject from any
angle, so it is not used as the front: `front → front-cutout` draws a straight front view from it,
and the back and right side are drawn from that front.

## 2f. Spot fix

`prop-3d` and `character-3d` with `fix_version=v000N` and `spots` replace everything up to
processing with that version's processed mesh: `source` (copies it, with its licence records) →
`process` (`mesh.patch-spot`) → the rest as usual, rigging included. A spot is
`mode,x,y,z,size`, joined by `;`, in the model's own glTF coordinates; sizes are 1.2, 2.5 and 4.5 %
of the height.

- `repaint`: the source picture's pixels again, for paint faults. Needs a model made from a picture
  and processed with this release or later.
- `fill`: cut the surface round the point and cap the opening. `smooth`: relax bumps and ridges.
  Both are followed by a repaint where it is possible.

The earlier version is left untouched, and the disclosure still names what made the original mesh.
In the studio, "Fix a spot" on a version lets you click the places.

## 2g. Picture brush

`brushes` (JSON list of `{"on": "front"|"back", "mask", "text"}`) redraws painted parts of a source
picture before anything is made from it: `mask-<side>-n` → `brush-<side>-n` (`image.brush`, FLUX.2
edit), applied in order, the last one of each picture waiting for approval. The generator sees the
picture with the painted area flat grey, and only that area is pasted back. It takes several minutes
per stroke on a 16 GB Mac, and may not draw what was asked: look before approving. In the studio,
"Brush the picture" on a version.

## 2h. Skins

`skin_version` + `skin` ("make the boots white") repaints a finished model without changing its shape:
`base` (its mesh, final model, saved shape and pictures) → `skin-front` (`image.recolour`, FLUX.2
edit, waits for approval) → `front-cutout` (and the same for the back) → `source`
(`mesh.repaint.shape`: Pixal3D paints the saved shape from the new pictures) → `pixel-match` →
`process` (`mesh.bake-paint`: that paint onto the old UVs) → `rig` (characters: the old rigged model
with the new textures) → the usual validate, engine check and package.

Nothing is meshed or rigged again: only the colour and roughness/metalness textures change. The shape
is saved by a patched `trellis-cli` (`source:shape`), so models made before this have none. A new
picture whose cut-out moved more than 2 % stops the run before painting; try another `skin_seed`.
Not for four-view models, imported files or prop sheets. `skin_*`, `fix_version` and `spots` are not
carried into later revisions.

## 2i. Roblox export

Not a stage: `asset roblox <id> --to <folder> [--version] [--kind] [--height-studs] [--longest-studs]`
reads a packaged (so approved) version and writes `<folder>/<name>-<version>-roblox/`: `model.glb`
sized in studs (1 stud = 0.28 m), `color`/`normal`/`roughness`/`metalness` PNGs, `check.json`,
`HOW-TO-IMPORT.txt` and `LICENSES.md`. A prop sheet gets one folder per prop. LODs are not copied.
Bones are rebuilt to rest without rotation and animations are removed, because Studio played them
wrong in AssetFurnace's tests. The checks (20,000 triangles per mesh, 4,000 for an accessory, 2048 px
textures, 4 bones per vertex) report and change nothing; lower `max_triangles` and run a new version
to get under. Needs numpy and Pillow in the AI venv. An existing folder is never replaced.

## 2j. Hunyuan3D (opt-in)

`provider.source=hunyuan3d` in `prop-3d` and `character-3d`. Tencent's licence does not apply in the
EU, the UK or South Korea, so it is off until the person at the machine agrees:
`python -m tools component accept hunyuan3d --country <code>` (or "Read terms" under Models
& tools), then `component install hunyuan3d` (about 14 GB, Apple Silicon, needs `uv`).
`component revoke hunyuan3d` turns it off. The country is what the person declares; Apollo cannot
check it. Output is classified `territory-restricted`, so disclosure reports flag it: it must not
ship where the licence does not apply. A cut-out stage (BiRefNet) comes first; no Pixel Match, back
views or skins. Never run by Apollo, so speed, memory, quality and which way the model faces are
unknown.

## 2j2. Direct3D-V3: add detail to a mesh (Linux, NVIDIA)

The `mesh.refine` node takes a cut-out picture and a mesh of the same object (from `mesh.from-image`
or a file) and makes a finer mesh at 512, 1024 (default) or 1536, kept at the coarse mesh's size and
place. Install "Direct3D-V3" under Models & tools: CUDA 13 toolkit, a C++20 compiler, an RTX 30 card
or newer, about 22 GB of weights, and access to the gated DINOv3 encoder (`hf auth login`).

- `original` (optional) is the colour picture when `image` is a normal map or clay render of it,
  which upstream says gives sharper relief. Both need a transparent background.
- `texture` paints colour. It needs the "Direct3D-V3 painting" component, which asks for approval:
  upstream renders with nvdiffrast, licensed for non-commercial use. Painted output is marked
  `non-commercial`. Without it the result is geometry only.
- Upstream's full pipeline is the `direct3d-model` template: `mesh.coarse` (VecShape) and
  `image.draw-normal-map` (Qwen-Image 2.1 Turbo, upstream's prompt and 1280 px) feed `mesh.refine`,
  keeping 2,000,000 triangles. Each is its own component with its own approval. VecShape has Tencent
  code that excludes the EU, UK and South Korea (output `territory-restricted`); Qwen is under its
  research licence (`non-commercial`). About 19 GB and 33 GB of weights.

Never run by Apollo, so speed, memory, quality and whether the two meshes line up are unknown.

## 2k. Four-legged characters

`character-3d` with `body=quadruped` (rig: SkinTokens) and `motions=idle,walk`: blender-kiln's
`quadruped.py` scripts the two cycles and checks the legs never lock straight. The clips are
`idle_loop` and `walk_loop`, walking in place; the walk's ground speed is in the stage record
(`walk_speed_m_s`), and a game must move the animal at that speed or the feet slide. Set
`target_height_m` to the animal's own height (the default, 1.8, is a person's). A picture or file
seen side-on needs `facing=left` or `right`; an animal is then squared up by its left/right symmetry
(within 30°), because a model a few degrees crooked loses a leg in the rig. One real run (a drawn dog,
M1 Pro 16 GB) passed the Godot check after a 17° correction. Its walk was a short, slow, slightly
crouched step (0.056 m/s): the tool shortens the stride until straight-standing legs stay bent. The rig is refused when a leg, the neck or the head
cannot be found, which happens when legs touch or hide each other. No running, sitting or other
motions, and no Unity names.

## 2l. Hero face

`character-3d` with `hero_face=yes` (from a picture, humanoid, Pixal3D): a throwaway rig finds the
head, the head is cropped from the picture, upscaled 4x with Real-ESRGAN, built on its own by
Pixal3D and grafted onto the body before the real rig. It costs a second Pixal3D run; the triangle
budget gives the head a third. Skins and spot fixes are refused on a grafted version. Real-ESRGAN,
`trimesh` and `rtree` install from Models & tools > Downloads.

Departures from AssetFurnace: the old head is removed whole (its "liner" showed all over the back
of the head, being deeper than the new one), and normals are shared across texture seams (they came
out patchy). Both were decided from one character.

**Neck cut.** When no collar is found automatically, set `neck_cut` (percent of the model's height),
or use "Neck cut" on the asset page. `graft_version` redoes only the graft, rig and motions from a
hero version, about 2 minutes instead of about 30. The graft report's `head_region_percent` gives
the range; useful values are a little above its lower figure. Below the cut, the neck is measured
from the new head itself (its narrowest slice), and only what lies outside it goes.

One real character (a drawn man, M1 Pro 16 GB): at 84% the dark scraps round the neck are gone and
the chin is whole; a jagged edge where skin meets shirt remains. The measurement is also checked on
made-up head shapes at different scales. Not tried on a second real character, long hair, a helmet
or a high collar, nor in a game engine.

## 2m. 2D images and sprites (`sprite-2d`)

Draw pictures from a description, or bring one; cut out the background; make sprites; check them;
package PNGs, `atlas.png`, `atlas.json` and any SVGs.

- **Smooth art** (`style=smooth`): trim, `split` a sheet into items, resize (`size`), colour limit.
- **Pixel art** (`style=pixel`): finds the painted grid and keeps one real pixel per block. Grids
  may be uneven or drift. A picture with no grid is refused (give `block`, or a `size` to shrink to).
  The test for "painted blocks" is the share of edges that run across or down; its threshold comes
  from a handful of pictures.
- **Redraw as pixel art** (`redraw=yes`, `pixel_canvas`): FLUX.2 klein with the XPixel LoRA
  (CC-BY-SA-4.0, so the version is "conditional") repaints any picture on an exact 8 px grid.
  Apple Silicon only, about 100-150 s a picture on a 16 GB Mac.
- **SVG** (`svg=yes`): flat colour shapes per sprite; pixel art as exact rectangles. Smooth art is
  traced from an enlarged copy, with the near-black colours merged and painted last so drawn
  outlines stay unbroken. It is an approximation: lines come out a little heavier, fine grain and
  soft shading are flattened, and small round holes become angular.
- **Parts for animation** (optional; other pictures are not affected). The whole picture is made
  first, then "Draw the parts" on that version: drag a box around each part and name it. FLUX.2
  klein draws each part again, whole, using the picture as reference, including what was hidden
  behind other things. Parts are not cut out of the picture. Each is then turned, scaled and moved
  to fit its box; SAM 2.1 (if installed) says which pixels of the picture are that part. Parts listed
  later lie on top. "Move parts" corrects position, size and angle without drawing again, "Draw it
  again" redraws one part, and each can have a pivot. Makes `assembled.svg` with one `<g>` per part
  (`data-pivot`, `transform-origin`), and `pivot_x/y` in `atlas.json`.
  Smooth art only, Apple Silicon only.

Measured on one machine, mostly one knight. Six parts took about 8 minutes on a 16 GB Mac. Automatic
placement was right for head, torso, shield and sword; one leg came out slightly low and was clipped
by the canvas edge, and one needed moving by hand. The model guesses what it cannot see and can
guess wrong (a bare thigh on an armoured leg); say what to draw, or draw it again. Without SAM 2 a
part is not turned more than 90 degrees. Background removal needs MPS, so a transparent background
is verified on macOS only. Not tried: the packaged files in a game engine, a rig or animation on the
parts, Windows, Linux.

## 2n. Music and sound effects (`music`, `sfx`)

`generate or import` → `ffmpeg-audio` (trim, loop, loudness, WAV and OGG) → check (listen, approve)
→ package (approve). No engine import check.

- **Music** comes from ACE-Step 1.5 (turbo, local; Models & tools > Downloads, about 11.5 GB, MIT) or a
  file. "Plan the song first" also loads its 1.7B language model; not yet run through Apollo.
- **Loops** are cut to whole 4/4 bars when a tempo is given, and the audio that followed the cut is
  faded into the start, so the last sample is followed by what followed it originally. A generated piece
  first loses its quiet intro and fade-out, and more is asked for to make up for it. For an imported
  file the tempo has to be its real one. The seam check compares the step at the join with the steps
  around it: it finds clicks, not a musical jump. Listen with "Play on repeat".
- **Loudness** is a plain gain to the target (default −24 LUFS), held back if the peak would pass
  −1.5 dBTP. One-shots are set by peak. No limiter.
- **OGG** is Vorbis. Without `libvorbis`, ffmpeg's own encoder is used (stereo only, lower quality);
  the report says which.
- **Sound effects** come from `sfx-synth` (Apollo's own, no download: interface and retro sounds), a
  file, or a description through MOSS-SoundEffect v2.0 (owner's choice; Apache-2.0, training data not
  disclosed). MOSS runs through a community MLX port (`xocialize/moss-soundeffect-mlx`, pinned), so
  **Apple Silicon only**; OpenMOSS's own CUDA code is not wired up. About 6.9 GB, 1 to 30 s a sound.
  One run on an M1 Pro
  16 GB: a 5 s sound at 100 steps took 14 minutes (the model always computes 30 s and cuts it).

## 2o. Finishing, joints and web copies

- `cleanup`: `auto` rebuilds only a heavy, broken mesh; `rebuild` always wraps a new sealed surface
  and bakes the textures onto it; `quads` also runs QuadriFlow (after a first collapse, which it
  needs) and falls back to triangles when it declines; `decimate` only collapses edges.
- `lods` with `lod_bake=yes`: each level is rebuilt from LOD0 with its own atlas, half the size of
  the one before. A level that cannot be baked is decimated.
- `web_copy=yes`: gltfpack (`-cc -kn -tw`) writes `.web.glb` beside each model. A loader needs
  `KHR_mesh_quantization`, `EXT_meshopt_compression` and `EXT_texture_webp`. The npm build of
  gltfpack cannot write WebP; textures then stay as they were. The engine check uses the plain file.
- `joint_version` + `joints` (`character-3d`, or "Move joints" on the asset page):
  `name=dx,dy,dz; …` in metres in the model's axes. The joint's node, its children and its inverse
  bind matrix are rewritten, so the rest pose does not change. Motions, checks and packaging run again.

## 2p. Picture models, GPU routes, add-ons and helpers

- `picture_model`: `flux` (default) or `qwen`, for concept, back, side, skin and brush pictures.
  Qwen-Image runs on stable-diffusion.cpp at 768 px and 8 steps.
- Hunyuan3D picks its route by machine: the MLX port (2.0) on a Mac, Tencent's own 2.1 code on Linux.
  NVIDIA needs a CUDA 12 toolkit; AMD needs ROCm 6.2 to 7.2 with `hipcc`.
- Add-ons use image-to-3dlab's `addon.json` schema 1. `source=addon` with `addon`, `addon_tool` and
  `addon_inputs` (one `name=value` per line). The tool must write one GLB; it then gets the same
  clean-up, checks and packaging, and its licence is recorded as unverified. A restricted input model's
  licence is **not** carried over: declare it yourself.
- Blender helpers (`packages/muse/src/muse/blender_helpers/`): scripts to run by hand or by an agent with a shell; each
  says whether it drives your open Blender or starts its own.

## 2q. Tilesets and materials

Pillow only; no model unless you ask for drawn pictures. Both end in a check gate and a package gate.

- `tileset-2d`: a sheet of yours cut into `cell_size` cells (empty ones dropped), or up to 16 tiles
  drawn one a line. Resized to `tile_size`, packed into one atlas with a Godot `TileSet` of square
  tiles. `seamless=auto` fades edges together only for drawn smooth tiles: a sheet's corners and
  pixel art are left as they are. No autotile or terrain rules, collision shapes or hex tiles.
- `texture-pbr`: the albedo (drawn or yours), made to repeat, and normal (OpenGL), height and
  roughness maps **estimated from its brightness**, not measured. A dark stain reads as a hole. A
  Godot `StandardMaterial3D` uses all but the height map.
- Checks: sizes, empty tiles, and the step across each wrap beside the steps inside the picture.
  With `engine=godot`, a scratch Godot project imports the package from a sub-folder and loads the
  resource: tile count and size, or the maps' sizes. Loading is not looking: nothing renders it.
- The seam fix fades in the picture shifted by half: a strong feature, such as one big stone, shows
  again near the edges. Look at it repeated before using it.
- `engine=generic`: the pictures and `layout.json` only. Unity and Unreal have no resource here.

## 2r. Workflows (`apollo.workflow/1`)

A workflow is a pipeline written as a JSON file: `nodes`, and `edges` between their typed ports
(`image`, `mesh`, `report`, `json`). `packages/muse/src/muse/workflow/` checks it and compiles it to an
ordinary pipeline, so approvals, resume, a run from a stage and licence records work as for a
built-in one. A version keeps its workflow in `version.json`.

```sh
python -m tools workflow export prop-3d --param source=procedural --out crate.workflow.json
python -m tools workflow check crate.workflow.json
python -m tools asset run <id> --workflow crate.workflow.json
```

```json
{"schema": "apollo.workflow/1", "id": "tidy", "label": "Tidy a model",
 "nodes": [{"id": "source", "type": "file.mesh", "params": {"path": "/models/chair.fbx"}},
           {"id": "process", "type": "mesh.process", "params": {"max_triangles": 5000}},
           {"id": "package", "type": "engine.export", "approval": "before"}],
 "edges": [{"source": "source", "sourcePort": "mesh", "target": "process", "targetPort": "mesh"},
           {"source": "process", "sourcePort": "mesh", "target": "package", "targetPort": "mesh"}]}
```

What changes from run to run goes under `inputs`, and a parameter takes it with `{"input": name}`:

```json
{"inputs": {"model": {"title": "Model to tidy"}},
 "nodes": [{"id": "source", "type": "file.mesh", "params": {"path": {"input": "model"}}}]}
```

`asset run <id> --workflow tidy.workflow.json --param model=/models/chair.fbx` gives it. An input
with a `default` may be left out. `licence` and `licence_note` written for a file are not applied to
another file given in its place: that one is `unknown` unless the run says otherwise. `export` turns
a file or prompt into an input that defaults to the one it was exported with.

Node types: `file.picture`, `file.mesh`, `image.generate`, `image.remove-background`,
`mesh.from-image`, `mesh.refine`, `mesh.coarse`, `image.draw-normal-map`, `mesh.paint-from-photo`, `mesh.procedural`, `mesh.inspect`, `mesh.process`,
`mesh.preview`, `check.prop`, `engine.export`. For 2D: `image.pixelize`, `image.part`,
`image.place-parts`, `image.sprites`, `image.tiles`, `image.material`, `version.picture`,
`version.part`, `preview.picture`, `check.sprites`, `check.tileset`, `check.material`,
`godot.load-resource`, `check.godot-resource`, `export.sprites`, `export.surface`. For audio:
`file.audio`, `audio.music`, `audio.sfx-preset`, `audio.sfx`, `audio.process`, `check.audio`,
`export.audio`. For props: `file.mask`, `image.brush`, `image.draw-front`, `image.draw-back`,
`image.draw-side`, `mesh.from-views`, `mesh.kiln`, `mesh.addon`, `mesh.lod`, `mesh.compress`,
`mesh.split-props`, `mesh.split-parts`, `mesh.run-script`, `mesh.name-parts`, `video.pick-frame`, `video.resize`, `video.match-colour`,
`video.sprites`, `list.numbered`, `list.pick`, `image.page`, `image.lighting-sphere`, `text.shots`,
`text.profile`, `export.interactive`, `image.join-ends`, `video.remove-background`, `video.track`, `mesh.orbit`, `video.lipsync`, `video.extend`, `video.between`, `video.swap`,
`video.refine-faces`, `image.refine-face`, `video.generate`,
`video.restyle`, `video.cut`, `video.crop`, `video.join`, `video.frames`, `video.from-frames`, `check.sheet`, `export.sheet`. For characters: `version.model`, `version.rig`,
`version.graft-parts`, `image.head-crop`, `mesh.graft-head`, `mesh.turn`, `mesh.rig`,
`mesh.bind-parts`, `rig.move-joints`, `rig.animate`, `rig.animate-quadruped`, `rig.animate-text`,
`rig.unity-names`, `check.character`. For changes to a model: `version.edit`, `text.script`,
`mesh.change`, `rig.still-there`, `mesh.copy`, `mesh.finishes`, `check.model`, `version.spot-base`,
`mesh.fix-spot`, `version.skin-base`, `image.recolour`, `mesh.repaint`, `mesh.bake-paint`,
`rig.repaint`. For marketplaces: `market.listing`, `market.download`. Compiled from text sources:
`image.pagan` and `audio.segan`. `image.pad-atlas` pads one picture into an atlas, and
`image.report` reports on a picture without stopping a run. For arranging a graph:
`utility.reroute` and `utility.note`. Model-free work on game pictures (`packages/muse/src/muse/imageops/`,
run by the `2d` provider, needs Pillow only): `image.palette`, `image.apply-palette`,
`image.swap-colours`, `image.key`, `image.snap-pixels`, `image.outline`, `image.trim`,
`image.resize`, `image.flip`, `sprite.sheet`, `sprite.rotations` (right only for a sprite seen
from above), `tile.seamless`, `tile.preview`, `tile.edges` (16 tiles by the four neighbours;
corners are not treated, and no TileSet is written), `mask.from-alpha`, `mask.adjust`,
`mask.apply`, `mask.crop` and `mask.stitch`.

Also model-free: by numbers, `image.concat`, `image.crop` (its region is what `mask.stitch` reads)
and `image.paste`; channels, `image.split-channels`, `image.combine-channels` (packed maps: an open
colour channel is black, an open alpha white), `image.split-alpha` and `image.set-alpha`; masks,
`mask.rect`, `mask.ellipse` and `mask.threshold`; `image.filter` (19 filters, one `amount`),
`image.text` (Pillow's own font), `image.normal-convert` (flips green, OpenGL ↔ DirectX),
`image.normal-from-height` (the edges wrap), `image.gif`, `image.gif-frames` (a sheet, with the speed
in its layout) and `image.convert` (PNG, JPEG, WebP, TGA, TIFF, AVIF).

With a model already in Apollo: `image.upscale` (Real-ESRGAN, 4x, a picture of at most 2048 a side)
and `image.edit` (FLUX.2 Klein changes the picture as the instruction says; the result is opaque, at
most 1024 a side).

Mesh nodes (Blender, `blender_scripts/mesh_tools.py`; axes as an engine shows them, Y up and the
front toward +Z): `mesh.origin` (each axis at the min, centre, max, centre of the surface or of the
footprint), `mesh.face` (turns the front toward an axis), `mesh.level`, `mesh.fit` (to a size in
metres), `mesh.watertight` (voxel remesh, optional flat base) and `mesh.unwrap` (both drop textures),
`mesh.extract-textures` and `mesh.apply-textures` (the material on most faces; one material on the
whole model), and `mesh.convert` (FBX, STL or USDZ). A rigged model can be moved, turned and scaled
evenly, not leveled or remeshed.

The **basic nodes** (`basic.*`) carry ComfyUI's class
names as titles: `LoadImage`, `LoadImageMask`, `SaveImage`, `PreviewImage`, `ImageScale`,
`ImageScaleBy`, `ImageInvert`, `ImagePadForOutpaint`, `ImageCrop`, `ImageCompositeMasked`,
`InvertMask`, `MaskToImage`, `ImageToMask`. They behave as ComfyUI 0.50.0 did side by side, within
2 of 255 levels, except that bicubic scaling differs more (up to about 20), pictures keep their
transparency, and the loaders take a file path. A mask of these nodes is white where something is to
be done. **Value nodes** (`PrimitiveInt`, `PrimitiveFloat`, `PrimitiveString`,
`PrimitiveStringMultiline`, `PrimitiveBoolean`, `StringConcatenate`, `StringReplace`,
`ComfyMathExpression` with `a` to `d`) are no steps: what they give is worked out before the run and
written into any setting it is connected to, except a script. Into a prompt it goes where the typed
text says `{}`, or after it, as text made during a run does.

`comfy.run` runs a ComfyUI workflow in your own
ComfyUI: export it with **Export (API)**, put the file in `~/apollo/comfy/` or the project's
`apollo/comfy/`, and approve it on the Workflows page. The node's settings say which input takes the
prompt (`prompt_to`, as `<node id>.<input>`), the negative prompt, the seed (every `seed` input
unless `seed_to` names some), the connected pictures (`images_to`, in order), and further values
(`settings`, one `<node id>.<input> = value` a line). It gives one picture: of the node named by
`output`, else the first saved one. `APOLLO_COMFY_URL` names another port on this computer. Each is a module in `packages/muse/src/muse/workflow/catalog/`, which holds its ports
and parameters.

- Levels of detail and web copies are packaged when they are connected to `engine.export`.
- `"seed": null` leaves a tool its own seed instead of the run's.
- A run from the web refuses inputs for an add-on and a source file for Kiln.
- A script node is named `script` and the node that runs it `change`, so a workflow runs at most one.
  It always waits for a person before it runs: only a person may approve `change` in the web app,
  and the asset page shows the script of `script`.
- In the same way a marketplace listing is read by a node named `listing` and fetched by one named
  `download`, which always waits for a person. `export` makes the model id an input of the run.
- `export` also makes an input of a version of the asset, a change script, finishes and motions, so
  that a run can give others.
- A `version.*` node reads a version of the asset the workflow runs on. What it takes is found by
  step name (`rig:mesh`, `body-process:mesh`, …), so a version made by a workflow whose nodes are
  named otherwise cannot be taken from.
- Meshes and pictures that only feed `mesh.graft-head` are marked generated, not processed.

- Some nodes take any number of connections on numbered or named ports: `image_1`, `image_2`, …,
  `audio_1`, …, and `part_<name>`.
- A workflow has at most one export node and one check node.
- `seed_offset` adds to the run's seed, so that several pictures or sounds differ. `frame` on
  `image.generate` is the text put around the prompt, with `{}` where the prompt goes.

- A node has `id`, `type`, and optionally `title`, `provider`, `params`, `approval` (`none`, `before`,
  `after`), `mode` (`mute`, `bypass`) and `position`. Anything else is refused.
- A muted node does not run, nor does what cannot do without it. A bypassed node does not run
  either: what took its output takes what was connected to its first input of that type, or nothing.
- `groups` are titled boxes (`x`, `y`, `width`, `height`) drawn around nodes. They run nothing.
- `subgraphs` names sets of nodes used as one node of type `subgraph.<name>`. Each has `nodes`,
  `edges`, the `inputs` (`{name, to: [{node, port}]}`) and `outputs` (`{name, node, port}`) it shows,
  and the `settings` (`{name, node, param}`) a use may set in its `params`. A subgraph may use
  another, not itself. A use may be muted or bypassed; gates are set on the nodes inside.
- Nodes of a subgraph run under their own ids. Where an id is taken, as in a second use, it is
  `<subgraph node>.<id>`; a node that must have a fixed name can then be used only once.
- A node's id is its stage id. A node named `preview` gives the asset its thumbnail.
- Settings are in the file: `--param` takes only `engine`, `name`, `seed` and `provider.<node>`.
  The asset's detail tier and target do not set a workflow's triangle budget or texture size.
- A file can name any file on the machine to import. A run started in the web app imports only from
  inside the project (`--files-under`), and no model format but `.glb`, since the others can name
  files elsewhere.
- The built-in pipelines stay in Python: their stages depend on their parameters. `export` writes
  the graph one of them builds; every built-in can be written. It refuses a stage that has no node
  type.
- Not built yet: subgraphs.

**An asset's own workflow.** `<asset>/workflow.json`, made when the asset is created from a workflow or
when its graph is saved in the editor. It is not one of the project's standard workflows.

**Every version has a graph.** A built-in run keeps what it built as `graph` in `version.json`, as a
workflow run keeps `workflow`; for a version from before that, it is written from the record when
asked. **Edit workflow** on an asset's Workflow tab opens the editor on the asset's own workflow, or, for an
earlier version, on that version's graph (`asset workflow <id> <version>`), with the run's inputs and seed, and
imported files read from the version's own copy. Running it makes a new version and reuses the
stages nothing changed: built-in runs record the same keys. A model that an agent's build scripts made has a
`mesh.build` node for each script instead of the import, chained through the Blender scene. The
scripts are known by the imported file's hash (`scripts/handed.json`); for an older import from
`apollo/incoming/`, they are the ones that had run by then. A build step is named `build` or
`build-N`, always waits for a person, and runs in the same sandbox as the agent's run, without write
access to the asset's scripts folder. Its export line writes to `apollo/incoming/` again.

**The library.** `packages/muse/src/muse/workflow_library.py` lists template workflows: a built-in with the
parameters it is exported with, such as `prop-3d-picture` or `sfx-prompt`. Each built-in has at
least one. `workflow templates` lists them and `workflow template <id>` writes one. A new built-in,
or a way of using one that people should start from, gets an entry there. A spot fix and a repaint
have none: the asset page picks their spots and pictures.

**In the app.** The **Workflows** page keeps a project's workflows in `apollo/workflows/`, as
`<id>.workflow.json`. A new one is empty, a copy of a template from the library, or a duplicate of
another of the project's. Its editor adds, wires, sets,
deletes and arranges nodes; **Undo** and **Redo** (⌘Z and ⇧⌘Z, or Ctrl) take back changes to the
graph, never a run or a file, until the page is left. An unfinished graph can be saved; it says what
it lacks and cannot run. `workflow types` and `workflow validate` are what the editor reads; unlike
`check`, `validate` compiles the graph without planning a run. **Add node** finds a node
type by name. A right-click on the empty canvas, or a connection let go there, opens a wheel of node
families with their nodes around it; after a connection it offers only what can be joined, and joins it.

Everything about a node is on the node: its settings, each with the port that can fill it, its
provider and its gate. Its `⋯` menu mutes, bypasses, duplicates, unpacks and deletes it, and the arrow
beside that folds the settings away. A selected node's title can be typed, and **Ask at each run** on a
setting makes it an input, whose default is what the setting was. An input's end of a connection can
be dragged to another input, or onto nothing to remove it. The minimap and snap to grid are on the
toolbar.

**Reuse.** A node a tool runs is taken from an earlier version of the asset when nothing that goes
into it changed: the tool, its version and licences, Apollo's pipeline code, the settings, and each
input's content and licence (`packages/hephaestus/src/hephaestus/stage_cache.py`). Importing a file, checks and packaging
always run. A node without a `seed` keeps the seed of the workflow's last version, so a repeat gives
the same result. Model weights and a tool's settings outside Apollo are not seen: use `--node` or
`--no-cache`.

| Flag on `asset run --workflow` | Effect |
|---|---|
| `--until <node>` | Run that node and what feeds it, nothing after |
| `--node <node>` | The same, and make that node's outputs again |
| `--no-cache` | Reuse nothing, and draw a new seed |

An approval carries over with the outputs it was given for. A gate in front of a node that nobody
passed still stops the run. A run from a stage makes that stage and what follows again.

**Custom nodes.** A node pack is a folder in `~/apollo/nodes/` (or `APOLLO_NODES`) or in the
project's `apollo/nodes/`. Every class that subclasses `apollo.Node` in its top-level `.py` files is
a node type, `custom.<pack>.<Class>`:

```python
import apollo

class Words(apollo.Node):
    INPUT_TYPES = {"required": {"text": ("STRING", {"default": "a b c", "multiline": True})}}
    RETURN_TYPES = ("WORDS",)            # optional: RETURN_NAMES, TITLE, CATEGORY, FUNCTION

    def run(self, text):
        return (text.split(),)

class Picture(apollo.Node):
    INPUT_TYPES = {"required": {"words": ("WORDS",)}}
    RETURN_TYPES = ("IMAGE",)

    def run(self, words):
        out = self.work_dir / "out.ppm"  # files go in self.work_dir
        out.write_text("P3 1 1 255 %d 0 0" % len(words))
        return (out,)
```

- The class attributes are read without running the file, so they are written out, not computed.
- `INT`, `FLOAT`, `STRING`, `BOOLEAN` and a list of choices are settings. Other types are ports.
- `IMAGE`, `MASK`, `MESH`, `AUDIO` and `VIDEO` are files: a node is given a path and returns one, and
  a version keeps it. Any other type stays in memory.
- Nodes that hand each other a value in memory, and any custom node between them, run as one stage in
  one worker process (`packages/hephaestus/src/hephaestus/nodes/`). It is reused as a whole, and a node in it cannot have an
  approval gate.
- A pack runs only after a person approved its exact files (**Workflows** page, or
  `nodes list` then `nodes approve <pack> --hash <hash>`).
- `pack.json` (optional) states the licence: `{"licence": "conditional", "source_url": "…"}`. Without
  it, what the pack makes is `unknown`.
- Not built: packages of the pack's own, images as arrays, lazy inputs, lists, node expansion,
  skipping nodes that no output needs, previews.

### Running a node over a list

A node may say `"each": "<input>"`: that input takes a list, the node runs once for each item and
every output is a list in the same order. `"take": {"<input>": 2}` instead gives the input the
second item. Both are for capability nodes that are not node packs and do not expand, on connected
inputs only. The editor writes them when a list is dragged into an input for one thing, and shows
them as a chip on the wire. One input of a node is run over; others take one item.

`utility.comment` is a note with replies that never runs.

### The agent node

`agent.run` gives an agent a task and passes on what it makes. `prompt` and `instructions` are
written on the node or wired from a text output (`text.value`, another agent); a wire goes where the
written text says `{}`, or after it. The same wiring works for the prose settings of other nodes
(`prompt`, `instruction`, `lyrics`, `prompts`), never for scripts. `context_1`, `context_2`, … take
any output: pictures are attached, short text files are included, and every file's path is given.
`model` is a model or agent from Settings, AI (the default one when unset); `role` is a team role.

Outputs: `text` is the reply; `image`, `mesh`, `audio`, `script` and `json` are the first file of
that kind, by name, that the agent wrote into the step's folder. A wired output the agent did not
make fails the step that needs it. Only an agent can write files; a plain model replies with text.

The pipeline writes a request into the run's job folder and the app answers it
(`muse_studio/agent_nodes.py`), so agent nodes run from the app, not the command line. Each step is a chat
called "Workflow step: <node>": what changes something waits for approval there. A run that waits
holds the heavy queue. The node sends its prompt and context to the chosen model and does not ask
for `--allow-remote`: choosing the model is the consent.

While that chat waits for an approval or an answer, the app keeps `agent-<node>.waiting.json` in the
run's folder. The version's stage then has `waiting.chat`, which the editor and the asset page
link to.

`answer` sets the shape of the reply (`packages/hephaestus/src/hephaestus/agent_answer.py`):

- `text` (the usual): whatever it replies.
- `choice`: one line of `choices`. `text` gives it as written there, whatever the case or quoting
  of the reply.
- `json`: JSON matching `schema`, on both `json` and `text`. Checked: `type`, `properties`,
  `required`, `additionalProperties` (true or false), `items` and `enum`. A schema with any other
  keyword is refused before the run.

A reply that does not fit is asked for once more, in a second chat, with the reason; then the step
fails.

### Guided templates and joining texts

`packages/apollo/src/apollo_games/guided_templates.py` holds starting points laid out as numbered frames with a "Start
here" note: `guided-game-asset`, `guided-sketch-asset`, `guided-art-directions`,
`guided-animated-character`, `guided-art-guide`, `guided-icon`, `guided-material`,
`guided-extend`, `guided-roblox-accessory`, `guided-blender-scene`,
`guided-retexture`, `guided-modular-kit`, `guided-song`, `guided-drawn-walk`, `guided-origin`, `guided-named-parts`, `guided-safety-check`, `guided-ad`, `guided-comic`,
`guided-figure` and `guided-find`. An `agent.run` step turns what was typed, or a picture, into text that
is wired into the drawing nodes; the nodes after the picture come from `prop-3d` and `character-3d`,
so a change there reaches them. Approvals wait after the drawing (and the T-pose).

`text.join` joins `text_1`, `text_2`, … made during a run, in number order, with `delimiter`
(a blank line unless set). Value nodes (`StringConcatenate`) still join typed text before a run.

### Documents, sheets, marks and files

- `file.document` takes `.pdf`, `.md` or `.txt`. `document.read` gives `text`, `image` (page `page`)
  and `sheet` (up to `max_pages` pages), and `figure_1` to `figure_8`, the pictures embedded in them. PDFs need the `pdf-reader` component
  (`~/apollo/engines/pdf`, or `APOLLO_PDF_DIR`). Text comes from the PDF's text layer: there is no OCR.
- `image.split-sheet` cuts a sheet on a plain or clear background into `part_1` to `part_8`, in
  reading order. `image.keep-subject` resizes around the subject.
- `mask.draw` takes `boxes` (`left top right bottom` per line) and `points` (`x y`), as fractions
  0 to 1.
- `image.edit` takes `image_2` to `image_4` as further references.
- `mesh.render` gives `front`, `right`, `back` and `left`. `mesh.bake` paints `low` from the model's
  textures; `mesh.attach` sets `part` on the model; `mesh.relief` raises a plate from brightness.
- `rig.apply-motion` copies a motion (`file.motion`: BVH, GLB, FBX) onto a rig by bone names, with
  the hips' travel scaled. Differing rest poses are not corrected.
- `audio.edit` cuts `start_s` to `end_s`, joins `audio_2` onwards and fades.
- `export.file` saves a file under `name`; a picture can change format.
- `image.to-svg` traces a picture into one path for each of `colours`, along pixel edges, simplified
  by `tolerance` pixels. Made for flat art; a photograph gives a very large file. At most 2048 px.
- `rig.sprite-frames` pictures `clip` from one side as up to 16 frames and a sheet, with a still
  orthographic camera and a clear background.
- `mesh.project-views` lays pictures framed like `mesh.render` (orthographic, elevation 0) back onto
  the model as its colour, in new UVs. Surfaces no picture faces (tops, undersides) keep much of
  their old colour, nothing checks what hides what, and other texture maps are dropped.

### Loading and sampling nodes

`diffusion.*` nodes hand a loaded model, text encodings and latents to each other in memory, so
those connected that way run as one stage, in the node worker, with the AI environment's Python
(provider `diffusers`). The stage takes its id from its first node; `VAEDecode` writes the picture.

- **Checkpoints** are Stable Diffusion 1.x `.safetensors` files in `~/apollo/models/checkpoints` (or
  `APOLLO_CHECKPOINTS`); a link to a file elsewhere will do. Apollo does not download one.
- **Licence:** `<name>.licence.json` beside the file, such as
  `{"licence": "conditional", "weights_licence": "CreativeML OpenRAIL-M", "source_url": "…"}`.
  Without it the licence is `unknown`. A `non-commercial` or `territory-restricted` checkpoint does
  not run.
- **No safety checker:** pictures are not filtered.
- **Samplers:** `euler`, `euler_ancestral`, `heun`, `dpmpp_2m`, `ddim`, `uni_pc`. `karras` and
  `exponential` work with all but `euler_ancestral` and `ddim`.
- **Inpaint:** white in the mask is redrawn. `grow_mask_by` widens it by that many pixels on each
  side. The rest of the latent is kept, but decoding changes pixels slightly: paste with
  `ImageCompositeMasked` to keep them exactly.
- **Areas:** each positive prompt is set against the negative over its own area; an area on the
  negative is refused.
- **LoRA:** `.safetensors` files in `~/apollo/models/loras` (or `APOLLO_LORAS`), in the kohya format
  (`lora_unet_…`, `lora_te_…`). One made for another kind of model is refused. The `lcm` sampler
  goes with the LCM LoRA: 4 steps, `cfg` about 1.5.
- **ControlNet:** Stable Diffusion 1.x files in diffusers' weight format, in
  `~/apollo/models/controlnet` (or `APOLLO_CONTROLNETS`). The one on the Downloads tab is scribble:
  it reads white lines on black. There are no nodes that make pose, depth or edge maps yet.
- LoRA and ControlNet files take a `<name>.licence.json` as checkpoints do.
- **Upscale models:** Real-ESRGAN x4plus weights, from the Downloads tab or
  `~/apollo/models/upscale_models`.
- On a Mac attention is computed in slices; whole, it fills 16 GB above 512x512.
- The same seed and settings do not give ComfyUI's picture. Prompt weights such as `(word:1.2)` are
  read as text. There is no batch size: a port is one file.
- A node that is not one of these cannot sit between two that share values, such as a picture
  operation between `VAEDecode` and a `VAEEncode` using the same loader. A second loader can.

## 3. Planned pipelines

| Pipeline | Stages (summary) | Status |
|---|---|---|
| `prop-3d` | above | **[in progress]** |
| `prop-3d-from-brief` | brief → concept image (`image.generate`, approved) → background removal → back and right side drawn (approved) → `prop-3d` with `from-views`; `views=none` or hf-trellis: `from-image`, no views | **[in progress]** |
| `character-3d` | concept → mesh → process (skin-safe) → auto-rig → skin-weight checks → animation → engine check | [designed]; rigging/motion providers chosen |
| `sprite-2d` | above (§2m) | **[in progress]** |
| `texture-pbr` | above (§2q) | **[built]** |
| `tileset-2d` | above (§2q) | **[built]** |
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

## Changing a model (`change-3d`)

`base` takes a version's model, `script` saves the Blender script, `change` waits for a person and then
runs it, and the usual validation, engine check and package follow. Params: `change_version`, `script`,
`notes`. The script finds the model in an empty scene, with `bpy`, `bmesh`, `mathutils` and `common`
imported (`blender_scripts/apply_change.py`); Apollo exports the result. It is not sandboxed. A rigged
model must keep its bones and animations; prop sheets are refused. `textures` ("id:1k,…") fetches
from Poly Haven after approval; the script reads the paths from `TEXTURES[id]`.

## Creating, copying and finishing (`create-3d`, `copy-3d`, `finishes-3d`)

`create-3d` is `change-3d` with an empty scene. `copy-3d` takes a `.glb` file, or another asset's
version with its licence records. `finishes-3d` adds colour finishes (`KHR_materials_variants`).

Checks and converted files do not make versions (`packages/muse/src/muse/outputs/`): `asset check` writes to
`<asset>/reviews/<version>/`, `asset convert` to `<asset>/outputs/<version>/`.
