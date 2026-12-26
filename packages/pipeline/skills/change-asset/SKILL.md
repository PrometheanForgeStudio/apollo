---
name: change-asset
description: Change an existing 3D model in Apollo (fix a note, reshape, recolour, clean up, animate a part) with a Blender Python script that a person approves, which makes a new version.
---

# Change an asset

You write a script; a person approves it; Apollo runs it on one version and saves a **new**
version. **You cannot approve it.** You do not drive Blender.

## Rules
- Change only what was asked. Keep everything else as it is.
- Never delete parts, lower the triangle count or simplify without asking first. Say what would
  be lost, then wait for the answer.
- Never spend money. One asset at a time.
- Keep a rigged model's bones, weights and animations.
- Look at the new version. A successful run is not proof.

## Steps
1. `list_assets()`, then `show_asset(asset_id)` to find the latest version.
2. `list_notes(asset_id)`. Each note has `state` (open, waiting, changed, done, declined),
   `last_error` and `point_blender` (the pinned spot: metres, Z up).
   Work on open notes. `waiting` means a script is already queued: do not send another.
   If `last_error` is set, fix that error first.
3. `view_model(asset_id, version)`. Look before writing anything. When a note has a picture,
   `view_note(asset_id, note_id)` shows what the person was looking at when they pinned it.
4. A note you cannot understand: ask with `reply_to_note(asset_id, note_id, question)` and stop.
5. Write the script and call `change_model(asset_id, version, script, note_ids)`.
6. Tell the person it is waiting for approval. Stop until it has run.
   The run stops at the approval, and `list_runs` shows it completed there.
   Watch `show_asset`'s `approvals`: `change` runs the script; after it the person also accepts
   `validate`, and may be asked about `package`. Never decide one of these yourself, even if
   your tools include `decide_gate`, `resume_asset` or `run_asset`.
7. `read_script_log(asset_id, new_version)`. On failure, correct the script and submit again.
8. `view_model(asset_id, new_version)`. Compare with the old version. Use review-asset.
9. `reply_to_note(...)`: say what changed, in one or two sentences. The person decides if the
   note is done. To point out something you noticed but were not asked to change, pin it with
   `add_note` instead of changing it.

## Script contract
- `bpy`, `bmesh`, `mathutils`, `common` are imported. The scene holds **only this model**.
- In a long script, `common.live()` after a step shows the model on the asset's page as it runs.
- **Never look up an object or material by a guessed name.** Use `common.mesh_objects()` and
  choose by position, size or material. To learn names, print them in a script and `read_script_log`.
- Metres, Z up, origin at the base. Keep it so.
- Do not export. No files (except the paths in `TEXTURES`), no network. 20000 characters.
- Never remove or rename bones or animations: the run fails. Prop sheets cannot be changed yet.
- Scanned textures: `change_model(..., textures=["<id>:1k"])`, see
  `read_skill("finish-asset", "references/texturing.md")`.

## Traps with an imported model
- Vertices are split along hard edges and UV seams. Merging them can make a faceted model look
  smooth, and bevel does little on split edges. See `read_skill("create-asset", "references/topology.md")`.
- Imported objects may use quaternions. Before setting `rotation_euler`, set
  `o.rotation_mode = "XYZ"`.
- Parts may share one material. Copy it before changing one part.
- On a rigged or animated model do **not** call `common.apply_transforms`, `common.join` or
  `common.origin_to_base`: they can break the rig or the animation.

## Worked example: a note says "this part is too thin and too dark"

```python
P = mathutils.Vector((0.27, -0.30, 0.45))   # the note's point_blender

def distance(o):
    ok, co, _, _ = o.closest_point_on_mesh(o.matrix_world.inverted() @ P)
    return (o.matrix_world @ co - P).length if ok else 1e9

meshes = common.mesh_objects()
for o in meshes:
    lo, hi = common.bounds([o])
    print(o.name, "size", [round(v, 3) for v in hi - lo], "dist", round(distance(o), 3))
target = min(meshes, key=distance)

# 1. thicker: scale X and Y about the part's own centre
lo, hi = common.bounds([target])
centre = (lo + hi) / 2
if target.data.users > 1:
    target.data = target.data.copy()
world, inverse = target.matrix_world.copy(), target.matrix_world.inverted()
for v in target.data.vertices:
    w = world @ v.co
    w.x = centre.x + (w.x - centre.x) * 1.3
    w.y = centre.y + (w.y - centre.y) * 1.3
    v.co = inverse @ w

# 2. lighter: copy its materials so other parts keep theirs
for slot in target.material_slots:
    if not slot.material:
        continue
    mat = slot.material.copy()
    slot.material = mat
    for n in mat.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED" and not n.inputs["Base Color"].is_linked:
            c = n.inputs["Base Color"].default_value
            c[:3] = [min(1.0, x * 1.6) for x in c[:3]]
print("changed", target.name)
```

If the model is one joined mesh, `target` is the whole model: select vertices near `P` instead.

## References
- `read_skill("change-asset", "references/animation-props.md")`: doors, lids, wheels.
