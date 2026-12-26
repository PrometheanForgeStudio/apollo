---
name: create-asset
description: Make a new 3D model in Apollo from a text brief or a reference image, by writing a Blender Python script that a person approves. Use when the asset has no model yet.
---

# Create an asset

You do not drive Blender. You write a script and submit it. A person reads and approves it in the
web app, Apollo runs it and saves a version. **You cannot approve it.** Never say or imply that you can.

## Rules
- Never spend money. Use no paid service.
- One asset at a time.
- Never remove or replace something that exists without asking.
- Record licences: say in the brief or your answer where every downloaded file came from.
- Look at the model after every run. A run that succeeded is not a model that is right.
- Answer in the language the person wrote in.

## Steps
1. `list_assets()`. If the asset already exists with a model, use the change-asset skill instead.
   If one of the same name has no model, ask whether to use it before making another.
2. `list_project_models()`. If a suitable file is already in the project, offer
   `import_project_model(path, name)` instead of building. Ask where the file came from.
3. Settle the brief: what it is, style, real size in metres, where it is used, engine.
   If a size is missing, assume the usual one and say that it is an assumption.
4. `create_asset(name, category, engine, brief)` if it does not exist yet. Then, if it has a
   reference image, `view_reference(asset_id)` and read
   `read_skill("create-asset", "references/reference-fidelity.md")`.
5. Before writing code, write down: every part and how it joins the others; 3 to 5 colours;
   one material per physical material.
6. Write the script (contract below) and call `create_model(asset_id, script)`. For scanned
   textures, see `read_skill("finish-asset", "references/texturing.md")`.
7. Tell the person a script is waiting for approval. Stop until it has run.
   The run stops at the approval, and `list_runs` shows it completed there.
   Watch `show_asset`'s `approvals`: `change` runs the script; after it the person also accepts
   `validate`, and may be asked about `package`. Never decide one of these yourself, even if
   your tools include `decide_gate`, `resume_asset` or `run_asset`.
8. `read_script_log(asset_id, version)`: what the script printed, or its error. If it failed,
   fix the error and submit again.
9. `show_asset(asset_id)`, `view_model(asset_id, version)`, then use the review-asset skill.
10. To fix something, use the change-asset skill (`change_model`).

## An existing model instead

When a ready-made model would do, look before building: `search_market` (Sketchfab, or Poly Pizza
with the person's key), then `get_market_model`. The person sees the author and licence and approves
the download; tell them the licence, and say so if it is non-commercial or unknown. Online AI
generation (FLUX and TRELLIS on Hugging Face) is the person's own choice on the asset's New version
form: you cannot start it.

## Script contract
- `bpy`, `bmesh`, `mathutils` and `common` are already imported. The scene is **empty**.
- Build round things with `bpy.ops.mesh.primitive_cylinder_add` / `primitive_torus_add`
  (`bmesh.ops` has no torus). A new spline has one point: `spline.bezier_points.add(count)`.
- Metres. **Z is up**, front is -Y. The model stands on Z = 0, centred on X = 0, Y = 0.
- `common.live()` after each big step shows the model on the asset's page while the script runs.
- Helpers: `common.mesh_objects()`, `common.join(objs)`, `common.bounds(objs)` (returns lo, hi),
  `common.select_only(objs)`, `common.apply_transforms(objs)`, `common.ensure_uvs(obj)`,
  `common.origin_to_base(obj)` (**one object only**: join first, or it stacks the parts),
  `common.material(name, (r, g, b), roughness=0.6, metallic=0.0)` (linear colour).
- Do not export. Do not read or write files (except the paths in `TEXTURES`, see texturing.md).
  No network. At most 20000 characters.
- Default budget: 20000 triangles, textures up to 2048 px.
- Do not add cameras or lights.
- Only Principled BSDF with plain values or image textures survives export. Noise, Voronoi
  and Color Ramp nodes are lost.
- `print()` what you want to check; read it with `read_script_log`.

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

common.apply_transforms(common.mesh_objects())
crate = common.join(common.mesh_objects())
crate.name = "SM_Crate"
crate.data.name = "SM_Crate_Mesh"
common.ensure_uvs(crate)
common.origin_to_base(crate)
bpy.context.view_layer.update()
lo, hi = common.bounds([crate])
print("size m", [round(v, 3) for v in hi - lo], "lowest z", round(lo.z, 4))
```

Join parts at the end only if nothing has to move. Keep a door or a lid as its own object.

## References (load with `read_skill("create-asset", path)`)
- `references/topology.md`: clean meshes and triangle budgets.
- `references/uv-materials.md`: UVs, material values, what survives export.
- `references/naming.md`: names of objects, materials and textures.
- `references/reference-fidelity.md`: when there is a reference image.
