# Optimise

Adapted from blender-kiln. Always report before and after (triangles, texture sizes, file bytes)
and keep the original: every step here is a new version or a new file.

## What to do without asking, and what to propose
- The **web copy** (`export_model(..., "web")`: WebP and Draco) touches no geometry and leaves the
  version as it is. Fine to make when the target is the web. Say Draco needs a decoder, and give
  the plain `glb` for previewing.
- **Reducing triangles, LODs and smaller textures** are proposals: show what will be lost and let
  the person say yes. After each step give before and after and ask: keep, undo or adjust.
- For the web, textures of 1024 are the default whatever the tier (2048 for close-ups or desktop).
  The web copy does not resize: propose the resize below first when textures are larger.
- Hand over a plain `glb` beside every compressed file and say which is for the site and which opens
  on a Mac: Quick Look opened neither Draco nor WebP.
- Also report `show_asset`'s validation warnings (triangles, ground contact, texture sizes,
  licences) in the summary.
- **Print: no optimising.** The STL or 3MF is the deliverable.
- "Best quality" means the detailed tier and no reduction.

## Measure first
`inspect_model` (triangles per object, textures and sizes) and `show_asset`. Past twice the top of
the detail tier (create-asset/references/topology.md), propose a reduction; below that, report it
and keep the model.

## Reduce triangles
Thin parts (straps, leaves, wires, blades) are **rebuilt, never decimated**: compare open and
non-manifold edges before and after and undo a reduction that opens them. Collapse keeps closed
shells closed better than aggressive external simplifiers. Several gentle passes beat one harsh
one. Other modes: `UNSUBDIV` on subdivided grids, `DISSOLVE` (planar) on flat-faced hard surfaces.

```python
TARGET = 8000
meshes = common.mesh_objects()
total = common.triangles(meshes)
for o in meshes:
    if o.data.shape_keys:
        print("kept whole (shape keys)", o.name); continue
    mod = o.modifiers.new("decimate", "DECIMATE")
    mod.ratio = max(min(TARGET / total, 1.0), 0.01)
    mod.use_collapse_triangulate = True
    o.modifiers.move(len(o.modifiers) - 1, 0)      # before an armature
    common.select_only([o])
    bpy.ops.object.modifier_apply(modifier=mod.name)
print("triangles", total, "->", common.triangles(common.mesh_objects()))
```
Import it with `import_project_model(..., max_triangles=TARGET)` so the check reports against it.

## Smaller textures
```python
LIMIT = 1024
for img in bpy.data.images:
    w, h = img.size
    if max(w, h) > LIMIT:
        k = LIMIT / max(w, h)
        img.scale(max(1, round(w * k)), max(1, round(h * k)))
        img.pack()
        print(img.name, (w, h), "->", tuple(img.size))
```

## A pipeline instead of Blender
For a heavy static mesh (scan, generated) with one material, `propose_run(asset_id, "prop-3d",
{"source": "import", "path": "<the version's GLB inside the library>", "max_triangles": ...,
"cleanup": "auto" | "rebuild" | "quads" | "decimate", "max_texture_px": 1024,
"texture_format": "webp", "lods": 2, "web_copy": "yes"})`. Read `list_pipelines` for the current
parameters. It joins the meshes, so do not use it on rigged or multi-part models, and it records
the licence you give it (`licence`), not the earlier version's: an import with `version` keeps the records.

## Skinned models
A rigged model keeps its bones and clips. Reduce before the weights, or check after
(`inspect_model`: bones that move nothing) and look at it. An animated creature is not handed over
before a close look in matcap at rest and, if the person can play it, mid-walk: on one cat that
found four faults the measures missed.
