---
name: change-asset
description: Change, fix, optimise, clean up, convert or inspect an existing 3D model in Apollo (a pinned note, reshape, recolour, wrong scale or origin, broken normals, too many triangles, a moving door or lid, an imported file) with a Blender Python script that a person approves, which makes a new version.
---

# Change an asset

You write a script; a person approves it; Apollo runs it on one version and saves a **new**
version. **You cannot approve it.** You do not drive Blender.

Answer in the language the person wrote the request in.

## Rules
- Change only what was asked. Keep everything else as it is. Start by inspecting; end a script by
  printing what it changed.
- **Never destroy silently.** Deleting parts, lowering the triangle count or simplifying: say what
  would be lost, then wait for the answer. Two cases are only logged: a print's remesh-then-decimate
  of a mesh you built, and a reduction the brief asked for on a mesh you built.
- Never spend money. One asset at a time.
- Keep a rigged model's bones, weights and animations.
- Look at the new version, from two opposite sides at least after texturing. A successful run is not
  proof, and numbers never replace a look.

## Steps
1. `list_assets()`, then `show_asset(asset_id)` to find the latest version, and
   `read_asset_log(asset_id)` for what was decided before.
2. `list_notes(asset_id)`. Each note has `state` (open, waiting, changed, done, declined),
   `last_error` and `point_blender` (the pinned spot: metres, Z up).
   Work on open notes. `waiting` means a script is already queued: do not send another.
   If `last_error` is set, fix that error first. Read the thread's earlier replies before trying
   again. On a note written on an earlier version, trust object names over the point.
3. `view_model(asset_id, version)`. Look before writing anything; `views=["under"]` for the
   underside, `close=[[x, y, z, size]]` in millimetres for a close-up, `mode="matcap"` for shape
   without colour. When a note has a picture, `view_note(asset_id, note_id)` shows what the person
   was looking at when they pinned it.
4. `inspect_model(asset_id, version)`: each object's size, triangles, open and non-manifold edges,
   pieces, UVs, materials; textures; bones and clips. Use its names in the script.
5. A note you cannot understand: ask with `reply_to_note(asset_id, note_id, question)` and stop.
6. Write the script and call `change_model(asset_id, version, script, note_ids)`. Pass
   `max_triangles` when the budget is not the default 20000.
7. Tell the person it is waiting for approval. Stop until it has run.
   The run stops at the approval, and `list_runs` shows it completed there.
   Watch `show_asset`'s `approvals`: `change` runs the script; after it the person also accepts
   `validate`, and may be asked about `package`. Never decide one of these yourself, even if
   your tools include `decide_gate`, `resume_asset` or `run_asset`.
8. `read_script_log(asset_id, new_version)`. On failure, correct the script and submit again.
9. `view_model(asset_id, new_version)` and `inspect_model` again. Compare with the old version. Use
   review-asset.
10. `reply_to_note(...)`: one sentence, then one line per change, **before → after**, in the person's
    own words. Never mark a note done: the person decides. To point out something you noticed but
    were not asked to change, pin it with `add_note` instead of changing it.
11. `log_asset`: what changed, the counts before and after, what is still open.

## Jobs without a note

| Asked | Do |
|---|---|
| "Where does this asset stand?" | `show_asset`, `list_notes`, `read_asset_log`: versions, what waits for approval, open notes, next step |
| "Inspect it" | `show_asset`, `inspect_model`, `view_model`; a print: `check_model(..., "print")` and say the verdict |
| "Clean it up" | `references/import-cleanup.md` |
| "Texture it" | finish-asset skill, `references/texturing.md`; if it is already textured, ask: replace or add to |
| "Optimise it" | finish-asset skill, `references/optimize.md`: report before and after, keep the original |
| "Convert it" | `export_model(asset_id, version, format)`: glb, fbx, usdz, stl, stl-parts, 3mf, stl-flat, coupon, lods, web, blend, bundle |
| A file to bring in | `list_project_models`, `inspect_project_model(path)`, `import_project_model(path, name)`; to vary a model without touching it, `duplicate_model` |
| Rig or animate a character | animate-asset skill |
| Doors, lids, wheels, levers | `references/animation-props.md` |

## Script contract
- `bpy`, `bmesh`, `mathutils`, `common` and `TEXTURES` are there; import `math`, `numpy` as needed.
  The scene holds **only this model**, as its GLB imports.
- In a long script, `common.live()` after a step shows the model on the asset's page as it runs.
- **Never look up an object or material by a guessed name.** Use `common.mesh_objects()` and
  choose by position, size or material, or use the names `inspect_model` gave.
- Metres, Z up, origin at the base. Keep it so. Measure from vertices (`common.bounds`), not
  `bound_box`.
- Do not export. No files (except the paths in `TEXTURES`), no network. 20000 characters.
- The export applies modifiers (bigger files for Array and Mirror), except on a rigged model, where
  a modifier left in place is lost: apply it yourself.
- Never remove or rename bones or animations.
- Scanned textures: `change_model(..., textures=["<id>:1k"])`, see the finish-asset skill's
  `references/texturing.md`.

## Traps with an imported model
- Vertices are split along hard edges and UV seams. Merging them can make a faceted model look
  smooth, and bevel does little on split edges. Use `weld_keep_shading` (create-asset skill,
  `references/topology.md`).
- Imported objects may use quaternions. Before setting `rotation_euler`, set
  `o.rotation_mode = "XYZ"`.
- Parts may share one material, or one mesh. Copy it before changing one part.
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

## References (load with `read_skill("change-asset", path)`)
- `references/import-cleanup.md`: checking and cleaning a model brought in or generated.
- `references/animation-props.md`: doors, lids, wheels.
