---
name: animate-asset
description: Rig a character or creature in Apollo and give it motion (skeleton and skin weights, walk, run, idle, jump, dance and other preset clips, four-legged walk and idle, motion from a sentence, blinks, joint fixes, checking clips), and prepare a mesh so that it can be rigged (T-pose, welding, retopology).
---

# Rig and animate

Two kinds of run do the heavy work, and you only **ask** for them: `propose_run(asset_id,
pipeline, params)` queues it, a person reads it on the asset's page and approves it, then Apollo
runs it and saves a new version. **You cannot approve it.** Changes to the mesh or skeleton that
no pipeline does you make in Blender through Blender MCP (change-asset skill), without approval.

Answer in the language the person wrote the request in.

| Pipeline | Does | Needs |
|---|---|---|
| `character-3d` | rigs a model (and can play motions in the same run) | a file, a picture, or `from_version` |
| `animate-3d` | motions on a version that already has a rig; nothing is re-meshed or re-rigged | `from_version` |

## Rules
1. **A biped that will be rigged is in a T-pose**: arms out and level, palms down, legs about
   shoulder width apart, thumbs forward, fingers slightly spread, neutral face. A quadruped keeps its
   natural standing stance, legs straight under the body. The auto-rig also reads an A-pose; arms
   down or fused to the body it does not. Measure the pose (`inspect_model` gives
   `upper_arm_degrees_from_level` once there is a rig; before, look from the front); to convert,
   `references/characters.md` § Converting a pose.
2. **Never choose a rig without measuring vertices ÷ deform bones.** Below about 20 vertices per
   deform bone automatic weights cannot localise and the result is mush. A rig too dense is not a
   better rig. `references/rig-pipeline.md` § Which rig.
3. **Weight only a welded mesh.** Split edges give each copy of a vertex its own weights and the
   mesh opens at every joint.
4. **Pose it before trusting it, and judge motion with numbers** (`check_model(..., "motion")`) as
   well as your eyes. `view_model` shows the rest pose as stills: you have not seen it move. Ask the
   person to play the clips on the asset's page.
5. A rigged model's bones and clips must survive a change: renaming or removing one fails the import. Adding is allowed.
6. Say the licences: preset clips (NVIDIA notice), UniMate (**non-commercial**).
7. Only when motion or a rig was asked for.

## Steps
1. `read_asset_log`, `show_asset`, then `inspect_model(asset_id, version)`: objects, vertices, open
   edges, separate pieces, bones, deform bones, bones that move nothing, clips, frame rate.
2. `list_providers()`: `skintokens` (auto-rig, about 5.6 GB), `kiln-motions`, `kiln-quadruped`,
   `unimate` (about 3.2 GB, non-commercial), `blender-rigify`. A missing one: say what it is, its
   size and its licence, and send the person to **Models & tools**. Never install anything.
3. Pick the route (below), tell the person which and why, and `propose_run`. `plan_pipeline` with
   the same parameters first shows problems without queuing anything.
4. Wait for approval. `list_runs`, `read_run_log(run_id)` when it fails: the rigger names the bone
   it could not find. The run also stops at `validate` for the person.
5. `inspect_model` (bones, dead bones, clips), `check_model(asset_id, new_version, "motion")`,
   `view_model`. Report each clip's numbers and every missed target.
6. `log_asset`: route, parameters, numbers, what is open.

## Which route

| Subject | Route |
|---|---|
| The model ships its own clips | keep them: import it as it is (`import_project_model`), do not re-rig |
| Humanoid to rig (imported, generated, or built by script) | `character-3d`, `provider.rig=skintokens` |
| Quadruped built by script here | its own hand-built skeleton (`references/rig-pipeline.md` § Hand-built), then `animate-3d` |
| Quadruped imported or generated | try `character-3d` with `body=quadruped`, and a hand-built one; keep the one that bends better |
| Humanoid, a move in the preset list | `motions` (idle, walk, walk_woman, run, jump, wave, dance, cheer, death, fight_stance, flying_kick, hit_react, kata, kick, punch, punch_combo, roll, roundhouse, sit, sneak, strafe_left, sword_swing) |
| Quadruped, idle or walk | `motions` with `body=quadruped` (`idle`, `walk` only) |
| Other quadruped moves (run, jump, sit, attack) | the asset's own clips or keys by script. **Not UniMate** |
| Biped or winged, a move not in the presets, wings | `animate-3d` with `text_motions` (UniMate) |
| Lamp, chest, door, wheel | keyed rigid parts: change-asset skill, `references/animation-props.md` |
| A motion from a video | not supported |

Typical calls:

```
propose_run(a, "character-3d", {"from_version": "v0002", "provider.rig": "skintokens",
                                "max_triangles": 30000, "motions": "idle,walk,run"})
propose_run(a, "animate-3d",   {"from_version": "v0003", "motions": "jump,dance", "speed": 1.0})
propose_run(a, "animate-3d",   {"from_version": "v0004", "body": "quadruped", "motions": "idle,walk",
                                "lid_blink": "Y:114"})
propose_run(a, "animate-3d",   {"from_version": "v0003", "text_motions": "An object waves."})
```

## References (load with `read_skill("animate-asset", path)`)
- `references/rig-pipeline.md`: which rig, every parameter, the auto-rig, hand-built skeletons,
  weights, checks, fixing joints.
- `references/animation.md`: rules for any motion, presets, quadrupeds, UniMate, keys by script,
  the motion check.
- `references/characters.md`: poses, rigging patterns, creatures, stylised humanoids, retopology,
  export traps, the validator.
