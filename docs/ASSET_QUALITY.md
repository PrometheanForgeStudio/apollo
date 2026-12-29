# Asset quality: validation profiles and completion levels

Code: `backend/tools/core/validation.py` **[designed]**, GLB measurement in `packages/pipeline/tools/core/glb/` **[in progress]**.

## 1. Report format

Every validation produces a report; the UI shows errors, warnings and info separately.

```json
{
  "schema": "apollo.validation/1",
  "profile": "prop-3d",
  "target": "stages/process/model.glb",
  "passed": true,
  "counts": {"error": 0, "warning": 1, "info": 4, "skipped": 0},
  "checks": [
    {"id": "mesh.triangles", "label": "Triangle budget", "severity": "warning",
     "status": "pass", "measured": 1340, "expected": "<= 20000", "message": ""}
  ]
}
```

- `severity`: `error` (must pass for `validated`), `warning` (shown, does not block), `info` (a measurement).
- `status`: `pass`, `fail`, `skip` (could not be measured; says why).
- A subjective judgement ("looks like a crate") is never a check. Visual review is a human
  approval recorded separately.

## 2. Profile: `prop-3d` (static prop)

| Check id | Severity | Rule |
|---|---|---|
| `glb.parse` | error | file is a GLB 2.0 the reader can parse |
| `glb.structure` | error | no structural errors (accessors in bounds, indices < vertex count, referenced materials/images exist) |
| `mesh.present` | error | ≥ 1 mesh primitive with triangles |
| `mesh.finite` | error | no NaN/Inf positions |
| `mesh.triangles` | warning | triangles ≤ `max_triangles` |
| `mesh.normals` | warning | every primitive has `NORMAL` |
| `mesh.uvs` | error if textured, else warning | every primitive has `TEXCOORD_0` |
| `material.assigned` | warning | every primitive has a material |
| `texture.size` | warning | every embedded image ≤ `max_texture_px` (default 2048) and power of two |
| `texture.external` | error | no external image URIs (GLB must be self-contained) |
| `scale.height` | error | height (Y-up) within ±5 % of `target_height_m` when set; else between 1 cm and 100 m |
| `origin.base` | warning | bounds min Y within 1 % of height of 0 (sits on the floor) |
| `origin.centred` | warning | XZ centre within 5 % of size of the origin |
| `extensions.required` | error | every `extensionsRequired` entry is supported by the target engine |
| `skin.absent` | info | reports skins/joints (a static prop should have none) |
| `processing.non_manifold` | info | open/non-manifold edge count from Blender (open meshes are common in game props) |

Engine check (`engine.import-check.godot`), separate report:

| Check | Severity | Rule |
|---|---|---|
| `godot.import` | error | headless import produced the imported scene under `.godot/imported/`. The exit code is **not** trusted: Godot 4.7.2 exits 0 on failed imports (research, `docs/RESEARCH/candidates-characters-vfx-worlds.md`), so the check reads the log and the files |
| `godot.load` | error | the scene loads as `PackedScene` and instantiates |
| `godot.meshes` | error | ≥ 1 `MeshInstance3D` |
| `godot.aabb` | warning | engine AABB height matches the GLB height within 1 % |
| `godot.errors` | warning | no `ERROR:` lines in the importer output |

## 3. Completion levels

Defined in `docs/PRODUCT_VISION.md`. Derived, never set by hand:
`generated` (source stage completed) → `processed` (process completed) → `validated`
(validation report `passed`) → `engine-verified` (engine check passed) → `exported` (package written).

### Character levels (for `character-3d`, planned)
`mesh` → `textured` → `rigged` (skeleton + skin weights, every vertex weighted, ≤ 4 influences) →
`animated` (named clips present and play in engine) → `engine-verified`.

## 4. Other modalities (planned checks)

- **2D**: decodes; dimensions; colour mode; alpha present when required and not uniformly opaque
  (an alpha *channel* is not a matte); power-of-two for textures; tileability seam metric for
  tiling textures; atlas frame alignment and metadata consistency. Planned rules (from the
  `create-game-assets` skill, gamedev-skills 47ad654; numbers re-stated, no code copied):
  - `image.block-size` (warning): width and height multiples of 4 (BC/ETC2 block compression);
    power of two when the texture uses mipmaps.
  - `image.palette` (error, pixel-art profile): distinct colours ≤ the profile's `max_colors`;
    import settings nearest-neighbour, no mipmaps.
  - `image.tile-repeat` (warning, tiles): a 3×3 repeat shows no seam; tiles padded/extruded 1–2 px in atlases.
  - `image.anchor` (error, sprite sheets): every frame on one fixed canvas with one shared anchor
    (usually bottom-centre).
  - `image.colour-space` (error): normal, roughness and other data maps are not marked sRGB; only colour maps are.
- **Audio**: decodes (ffprobe); duration; sample rate; channels; leading/trailing silence; loop seam
  discontinuity for loops only. Loudness, measured with ffmpeg's `ebur128` filter (ITU-R BS.1770):
  - `audio.true-peak` (error): true peak ≤ −1 dBTP.
  - `audio.loudness` (warning): integrated loudness within the project's target. Default −24 LUFS ±2
    (PC/console), the target in Trial of the Gods' `docs/05-audio/audio-direction.md`; −18 LUFS ±2 for a
    handheld/mobile profile (Sony ASWG-R001). −14 LUFS is a streaming-music target, not a game one, and is
    not offered. Short one-shot SFX (< 3 s) are checked for true peak only: integrated loudness is not
    meaningful on them.
  - Applies to every audio provider, including SEGAN output and ACE-Step music.
- **VFX/shaders**: Godot headless load of the scene/shader with no errors; GDScript `--check-only`;
  particle count and overdraw budget estimates. A screenshot is never evidence of compilation.

## 5. Repairs

Repairs are offered only where a stage can actually perform them (`process` does: transforms,
merge, normals, budget, UVs, scale, origin). A check that has no automated repair says so.

## 6. Reference validator

Khronos glTF-Validator is the reference for glTF conformance. Apollo's reader is a fast, portable
subset; when glTF-Validator is installed, a `gltf-validator` provider adds its report (planned).
