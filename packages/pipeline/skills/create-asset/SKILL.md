---
name: create-asset
description: Make a new 3D model in Apollo (prop, furniture, building, vehicle, environment piece, character, 3D print) from a text brief or a reference image - by writing a Blender Python script, from a free marketplace model, from a file, or with AI generation - which a person approves. Use when the asset has no model yet.
---

# Create an asset

You do not drive Blender. You write a script and submit it, or you ask for a run. A person reads
and approves it in the web app, Apollo runs it and saves a version. **You cannot approve it.**
Never say or imply that you can.

Answer in the language the person wrote the request in, not the language of the machine, its paths
or its locale.

## Rules

1. **Never spend money.** No paid service, no credits. A free service that answers HTTP 402 has
   stopped being free: use another source, never pay. Never remove or paint over a watermark or
   attribution on a generated image.
2. **One asset at a time**, never a whole scene at once. Only the asset asked for: never an
   environment, a ground or a backdrop, and never generate one with AI.
3. **Never destroy silently.** Deleting parts, decimating, simplifying: propose it, say what is
   lost, wait for the answer, even when the person asked you to work on your own. Two cases are not
   destruction and are only logged: a print's remesh-then-decimate of a mesh you built (it is the
   build method), and a reduction the brief itself asks for on a mesh you built.
4. **Never hard-cap the triangle count.** The budget is a target; report when you pass it.
5. **Look at the model after every run** that changed geometry or materials, from two opposite
   sides at least after texturing. Numbers never replace a look: a UV defect on one corner has
   passed every count. A run that succeeded is not a model that is right.
6. **1 Blender unit = 1 metre**, Z up, front -Y, origin at the centre of the base.
7. **Record licences** of every downloaded or generated thing, in the log and your answer.
8. A biped that will be rigged is built in **T-pose** (arms out, level); a quadruped stands
   naturally, legs straight under the body. See the animate-asset skill before building one.
9. When a tool or model is missing, check `list_providers()` and `plan_pipeline(...)`, and send the
   person to the **Models & tools** page. Never install or download anything yourself.

## Steps and checklist

Copy this list into your answer for a full build and tick it as you go:

```
- [ ] Look for what exists        list_assets, list_project_models, read_asset_log
- [ ] Brief                       references/brief.md       confirmed, assumptions logged
- [ ] Source                      references/sourcing.md    marketplace, script, file or AI
- [ ] Intent                      palette, materials, finishes (below), logged
- [ ] Build                       the script contract (below), then approval
- [ ] Look                        view_model, inspect_model; read_script_log
- [ ] Clean                       change-asset skill
- [ ] Texture                     finish-asset skill, references/texturing.md
- [ ] Review rounds               review-asset skill
- [ ] Rig and animate             animate-asset skill (characters and moving things only)
- [ ] Export / optimise           finish-asset skill
```

1. `list_assets()`. If the asset exists with a model, use the change-asset skill. If one of the
   same name has no model, ask whether to use it. Then `read_asset_log(asset_id)`: an earlier
   session may have settled the brief already.
2. `list_project_models()`. If a suitable file is already in the project, offer
   `import_project_model(path, name)` instead of building (`inspect_project_model(path)` shows
   what is in it without adding it). Ask where the file came from.
3. Settle the brief: read `references/brief.md`.
4. Choose the source and say why: read `references/sourcing.md`.
5. `create_asset(name, category, engine, brief)` if it does not exist. `category`: prop,
   environment, character (also sprite, texture, ui, audio, music, vfx, other). `engine`: godot,
   unreal, unity, generic. With a reference image, `view_reference(asset_id)` and read
   `references/reference-fidelity.md`. For a 3D print, `references/print-modelling.md`.
6. **Write down the intent before the first primitive**, with `log_asset`: every part and how it
   joins the others; a palette with a role for each colour (main, secondary, accent); the materials
   (three at least on an object of several parts), each with its finish (matte, satin, gloss,
   worn metal...) — one material per physical material. For a character, a design sheet: silhouette,
   proportions in heads, hair, face, hands, clothes.
7. Write the script and call `create_model(asset_id, script, textures=None, max_triangles=None)`.
   The budget reported against is 20000 triangles unless you pass `max_triangles`; pass it for a
   detailed, background or print model (see `references/topology.md`).
8. Tell the person a script is waiting for approval. Stop until it has run. The run stops at the
   approval, and `list_runs` shows it completed there. Watch `show_asset`'s `approvals`: `change`
   runs the script; after it the person also accepts `validate`, and may be asked about `package`.
   Never decide one of these yourself, even if your tools include `decide_gate`, `resume_asset` or
   `run_asset`.
9. `read_script_log(asset_id, version)`: what the script printed, or why it failed. If it failed,
   fix the error and submit again. Do not guess Blender's API names twice: print what exists
   (`print(dir(x))`) rather than guessing again.
10. `inspect_model(asset_id, version)` (sizes, triangles, open edges, pieces, materials), then
    `view_model(asset_id, version)`. The default pictures have no underside: add
    `views=["under"]`, and close-ups with `close=[[x, y, z, size]]` in millimetres.
11. `log_asset`: what was built, the counts, what is still open. Then use the review-asset skill.
    To fix something, use the change-asset skill (`change_model`).

## Script contract

- `bpy`, `bmesh`, `mathutils`, `common` and `TEXTURES` are already there; `import math`, `numpy`
  and other standard modules as needed. The scene is **empty** (no default cube, camera or light).
- Metres. **Z up**, front -Y. The model stands on Z = 0, centred on X = 0, Y = 0.
- **Do not export** (Apollo exports a GLB), do not add cameras or lights, do not read or write files
  (except the paths in `TEXTURES`), no network. At most **20000 characters**.
- `common.live()` after each big step shows the model on the asset's page while the script runs.
- `print()` whatever you want to check; read it with `read_script_log`.
- Helpers:

| Helper | Does |
|---|---|
| `common.mesh_objects()` | every mesh object in the scene |
| `common.join(objs)` | joins them into one and returns it |
| `common.bounds(objs)` | `(lo, hi)` in world space, from the vertices (modifiers not evaluated) |
| `common.triangles(objs)` | triangle count |
| `common.select_only(objs)` | selects exactly these |
| `common.apply_transforms(objs)` | bakes every transform, parents too, and removes empties |
| `common.ensure_uvs(obj)` | Smart UV Project only when the mesh has no real UVs |
| `common.origin_to_base(obj)` | **one object only**: join first, or it stacks the parts |
| `common.material(name, (r, g, b), roughness=0.6, metallic=0.0)` | Principled material, **linear** colour |

- Only the Principled BSDF with plain values or image textures survives export. Noise, Voronoi,
  Wave, Color Ramp and procedural bump are lost (see `references/uv-materials.md`).
- Modifiers are applied by the export (a rigged model excepted): an Array or Mirror becomes real
  geometry, which makes the file larger; prefer to repeat copies in the engine at run time.
  Geometry Nodes is applied too: end the node tree with **Realize Instances**.
- Join parts only if nothing has to move. Keep a door, a lid or a wheel as its own object.
- Name objects, mesh data and materials by `references/naming.md`.
- Round things: `bpy.ops.mesh.primitive_cylinder_add` / `primitive_torus_add` (`bmesh.ops` has no
  torus). A new Bezier spline has one point: `spline.bezier_points.add(count)`. A curve with a round
  bevel is the way to make wires, handles and tubes.
- Turned things (bottles, posts, lamps): spin one profile with `bmesh.ops.spin(..., use_merge=True)`
  and give them cylindrical UVs.

### What validation checks after the script

The run fails on: an unreadable GLB, no mesh, NaN positions, a textured material on a mesh without
UVs, an image that stayed external, a height outside 0.01–100 m, an extension the engine lacks.
It warns (and keeps the version) on: triangles over budget, textures over 2048 px or not a power of
two, origin not at the base, model not centred on XY, a mesh without normals or material.

## Worked example: a wooden crate with iron bands

```python
def material(name, color, roughness, metallic=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)   # linear RGB, 0 to 1
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    return mat

def box(name, size, center, mat, bevel=0.008):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2,
                    affect="EDGES", profile=0.5)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    obj.location = center
    bpy.context.collection.objects.link(obj)
    return obj

wood = material("M_Wood_Pine", (0.33, 0.17, 0.06), 0.7)
dark = material("M_Wood_Dark", (0.14, 0.07, 0.025), 0.75)
iron = material("M_Metal_Iron", (0.28, 0.28, 0.30), 0.45, 1.0)

S = 0.6  # outer size, metres
box("Body", (S - 0.04, S - 0.04, S - 0.04), (0, 0, S / 2), wood)
for x in (-1, 1):
    for y in (-1, 1):   # corner posts enter the body
        box("Post", (0.07, 0.07, S), (x * (S / 2 - 0.035), y * (S / 2 - 0.035), S / 2), dark)
for z in (0.12, S - 0.12):   # bands stick out past the posts
    for side in (-1, 1):
        box("BandX", (S + 0.012, 0.03, 0.05), (0, side * (S / 2 - 0.009), z), iron, 0.003)
        box("BandY", (0.03, S + 0.012, 0.05), (side * (S / 2 - 0.009), 0, z), iron, 0.003)
common.live()

common.apply_transforms(common.mesh_objects())
crate = common.join(common.mesh_objects())
crate.name = "SM_Crate"
crate.data.name = "SM_Crate_Mesh"
common.ensure_uvs(crate)
common.origin_to_base(crate)
bpy.context.view_layer.update()
lo, hi = common.bounds([crate])
print("size m", [round(v, 3) for v in hi - lo], "lowest z", round(lo.z, 4))
print("triangles", common.triangles([crate]))
```

## Units and expected sizes

Front -Y, up +Z, origin at the centre of the base; the axes are converted at export. Usual heights
when the brief gives none (say it is an assumption): person 1.75 m, door 2.1 m, chair 0.85 m, table
0.75 m.

## Several assets in one session

After the first: reuse the settings (target, tier, style, engine) and resume at the brief; take
overrides on the fly ("same but lightweight"). Keep them coherent: the same scale (say so when
something is inconsistent), the same material palette ("earlier assets use M_Wood_Oak, same wood?"),
the same naming. Track the scene's triangle total and say when one asset takes a disproportionate
share. For many at once, see the finish-asset skill.

## Reporting

Report size, triangle count against the budget, what you looked at (and what you did not), the
checks' results with their numbers, licences, and what is still open. Then the next step.

## References (load with `read_skill("create-asset", path)`)
- `references/brief.md`: the parameters to settle and how to confirm them.
- `references/sourcing.md`: marketplace, file, script or AI; reference pictures; after a download.
- `references/ai-generation.md`: image-to-3D and concept art, local and online.
- `references/reference-fidelity.md`: when there is a reference image.
- `references/print-modelling.md`: modelling for a 3D printer.
- `references/topology.md`: clean meshes, budgets, decimation, LODs, welding.
- `references/uv-materials.md`: UVs, texel density, PBR values, what survives export.
- `references/naming.md`: names of objects, materials, textures and clips.
- `references/log.md`: the asset's production log.
