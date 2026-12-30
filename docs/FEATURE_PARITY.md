# Feature parity with AssetFurnace

Goal (owner, 2026-12-25): Apollo does at least everything AssetFurnace does, natively, and more.
AssetFurnace is the base to work from, not a tool Apollo depends on.

Source read: AssetFurnace 0.7.0, commit `019edc4` (README, `scripts/README.md`, MCP tool names).
This list comes from its documentation; its features were not run, and Apollo's column comes from
reading the code, not from new runs.

## Reuse rules

- AssetFurnace's code is Apache-2.0, as is Apollo. Copied code keeps its notices, and Apollo ships
  its `NOTICE` text and credits the project. Each copied file records the source commit.
- Model weights and motion clips have their own licences. Apollo's commercial, EU market decides.
- No Apollo feature may import from `~/assetfurnace`.

## Inventory

| Feature | AssetFurnace | Apollo today | To do |
|---|---|---|---|
| Text to picture | FLUX.2 klein, Qwen-Image; Mac, NVIDIA, AMD | FLUX.2 klein via mflux (macOS); your own ComfyUI workflows (`comfy.run`) | Windows/Linux generator |
| Background removal | BiRefNet-lite, all routes | BiRefNet, from-brief only | Also on image input |
| Brush to fix the picture | yes | no | new |
| Image to 3D: Pixal3D | yes | through AssetFurnace | own provider |
| Image to 3D: TRELLIS.2 | yes | trellis.cpp provider, not verified | verify, finish |
| Image to 3D: Stable Fast 3D | yes (Mac) | no | optional; free under US$1M revenue, registration |
| Front + back, four views | yes | no | new |
| Fix a spot (holes, bumps) | yes | no | new |
| Height, upright, centred | yes | yes | none |
| Finish: retopology, texture re-bake | yes | partial (`rebuild.py`, decimation) | extend |
| Finish: Pixel Match (source pixels on the model) | yes | no | new |
| Finish: texture compression | yes | size limit only | new |
| Prop sheets: split, 3 LODs, gltfpack | yes | no | new pipeline |
| Humanoid auto-rig (SkinTokens, MIT) | yes | Blender Rigify, scripted | add provider |
| Animation presets (21 moves) | yes | none | new; see licences |
| Quadruped rig and gaits | scripts, manual fitting | no | new |
| Skins (new paint, same shape) | yes | yes | done (PIPELINES §2h) |
| Hero face (detailed head graft) | yes | yes | done (PIPELINES §2l); collar join can be ragged |
| Roblox export, Unity bone names | yes | no | new |
| Studio viewer, compare | yes | viewer, version compare, plays first clip | clip picker |
| Agent access (MCP) | make, check, tweak | library and pipeline tools | a tool per new feature |
| Blender helper scripts for agents | about 40 | none | port those a feature needs |
| Model setup: size, licence, ask first | yes | status and hints; installs small tools only | install weights with consent |
| Add-ons | yes | reviewed plugins only | decide later |
| Provenance and licence record | yes | yes, with gates and deny list | none |

Apollo already has what AssetFurnace lacks: approval gates, asset versions, engine import checks
(Godot, Unreal, Unity) and projects. (It has providers for audio and 2D work, but had no pipeline
for either; 2D got one on 2026-12-25.)

## Progress (2026-12-25, branch `feat/feature-parity`)

The table above is where Apollo started. Done since:

- **Phase 1:** Apollo's own `pixal3d` provider and engine setup. Same picture and seed as an
  AssetFurnace run gave the same raw mesh (931,006 triangles, 606,631 vertices, same size and
  texture byte counts). macOS arm64 only.
- **Phase 2, partly:** levels of detail, prop sheets, WebP textures. Open: retopology and baked
  normal maps for LODs, mesh compression (gltfpack).
- **Phase 3:** `character-3d` from a picture or a mesh, SkinTokens rig, preset motions, Unity bone
  names, clip list in the viewer. One real character run to a Godot-checked package. Not ported:
  fit-joint corrections, a Unity import of the renamed avatar.
- **Phase 4, started:** Pixel Match. Front + back, four views, spot fix, picture brush, skins.
- **Phase 5, started:** TRELLIS.2 (one real run; colours darker than Pixal3D's) and the studio's model
  and dependency manager, Roblox export (checked in Blender; not yet imported into Roblox Studio).
  Hunyuan3D opt-in is written and tested with stand-ins, never run with the model.
  Four-legged rig with idle and walk (PIPELINES §2k).
  Hero face (PIPELINES §2l; one real run, ragged at the collar).
  Open: Stable Fast 3D.

## Finished (2026-12-26, branch `feat/finish-parity`)

Added: chosen rebuild and quad retopology, baked levels of detail, gltfpack, joint correction, FLUX.2
Klein on stable-diffusion.cpp, Stable Fast 3D, Qwen-Image, Hunyuan3D 2.1 on NVIDIA and AMD, Stable
Fast 3D on AMD, add-ons, and the Blender helper scripts. Models whose licence limits use carry a
warning and run once the Apollo user approves it (owner, 2026-12-26). Animation presets need nothing
more: blender-kiln ships the same 21 clips. The Pixal3D engine already builds with CUDA or HIP
(`pixal3d_setup.cmake_flags`).

Not ported:

- **Three helper scripts** built for one asset or one game, against the rule that Apollo is generic:
  `blender_walk_cycle.py` and `blender_idle_cycle.py` (one rigged fox) and `blender_stage_bake.py`
  (one game's bake spec). They are in image-to-3dlab at commit `019edc4`.
- **TRELLIS.2 from Microsoft's code:** Apollo runs TRELLIS.2 through the Pixal3D engine.
- **Anonymous usage counts, the news feed and bug-report upload:** they talk to AssetFurnace's service.
- **Its add-on list:** Apollo reads a list only if `APOLLO_ADDONS_INDEX` names one.

Ported but never run: Stable Fast 3D, Hunyuan3D, Qwen-Image and FLUX.2 on stable-diffusion.cpp (the
engine was unpacked and its options checked; no weights), the Blender helpers that drive a live
Blender, and everything on Windows, Linux, NVIDIA and AMD.

## Licences that limit parity

- **Hunyuan3D: an opt-in alternative** (owner, 2026-12-25), for users outside the EU, the UK and
  South Korea. Off by default. The licence also covers the output, so such models must not ship
  into those territories. Since 2026-12-26 this is a warning the user approves, not a block.
- **Motion clips:** AssetFurnace's were made with `Kimodo-SOMA-RP-v1.1` (NVIDIA Open Model License).
  `docs/RESEARCH/LICENSING.md` still lists reading that licence as a gap, and the deny list blocks
  any `kimodo` name although its reason names only the SMPLX variant. Read the licence before
  copying the clips. The fallback is CC0 clips (Quaternius, roadmap D5).
- **Not copied:** anonymous usage counts, the news feed and the bug-report upload.

## Order

Each phase ends with a real run, recorded, and its page in the studio and MCP tool.

1. **Own the 3D route:** Pixal3D provider, engine setup with weights outside `~/assetfurnace`,
   background removal on image input. Exit: same image and seed give a comparable mesh without
   AssetFurnace.
2. **Game-ready props:** retopology and re-bake, texture compression, LODs, prop sheets.
3. **Characters:** SkinTokens rig, animation presets, clip picker, Unity bone names.
4. **Picture fidelity:** Pixel Match, front + back, four views, picture brush, spot fix, skins.
5. **The rest:** TRELLIS.2, Hero face, quadrupeds, Roblox export, Stable Fast 3D.

Platforms: macOS arm64 is the only machine verified. AssetFurnace's prebuilt NVIDIA engine builds
are its own release files, so Windows and Linux need Apollo to compile or host builds.

## "More"

Started: 2D images and sprites (PIPELINES §2m). Candidates still open from `docs/ROADMAP.md`:
audio, textures, remote providers, Steam AI disclosure.
