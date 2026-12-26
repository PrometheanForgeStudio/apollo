# Export and convert

Adapted from blender-kiln. Apollo runs the exporters; you do not write export code.

## Formats
`export_model(asset_id, version, format)` writes a file kept with the asset and returns its path,
size and licence. It never changes the version.

**Import / convert in:** FBX, OBJ, STL, glTF and blend files in the project folder become assets
with `list_project_models` then `import_project_model(path, name)`; after that any export converts
it. Imported files are marked unverified for rights.

## Axes and units
| Context | Forward | Up |
|---|---|---|
| Blender (your scripts) | -Y | Z |
| glTF, GLB | +Z | Y |
| FBX (Unreal) | +X | Z |
| USDZ | - | Y |

Work in metres, front -Y, Z up, origin at the base. Apollo converts. STL and 3MF are written in
millimetres, Z up: 1 unit = 1 m in the script, so an 80 mm object is 0.08.

## What each format drops
- **glb**: nothing Apollo had. Only Principled BSDF values and image textures were ever in it:
  procedural nodes, colour ramps and mix shaders were lost when the model was made.
- **web**: WebP textures (quality 85) and Draco. Textures keep their size. Needs a decoder; some
  previewers (Mac Quick Look) open neither: give a plain `glb` for previewing.
- **fbx**: materials often need rebuilding in Unity and Unreal. Written with FBX_SCALE_ALL, deform
  bones only, no leaf bones, textures embedded. Finishes are lost.
  - Unreal: collision meshes are named `UCX_<MeshName>`; levels `<Name>_LOD0`, `_LOD1`; a skeletal
    root bone wants to be X-forward. Unity: scale factor 1.
- **usdz**: PNG and JPEG only (WebP is converted), vertex colours are baked into a texture, one
  active clip, default finish only.
- **stl**: one mesh, no colour, no parts. **3mf**: one object per part, so a slicer can move and
  colour them; no textures. A rigged model is written in its rest pose.
- **lods**: full, 50 % and 25 % copies. Shape keys keep an object whole. No 10 % level: make one
  with a decimate script if asked. Suggested switch distances: full near, half at medium, quarter
  far; a 10 % level only for distant scenery.

## Texture sizes
| Use | Base colour | Normal | Roughness/metal |
|---|---|---|---|
| Web, mobile | 1024 | 1024 | 512 to 1024 |
| Desktop, console | 2048 | 2048 | 1024 to 2048 |
| Hero asset | 4096 | 4096 | 2048 |

Power of two. 1024 is the web default whatever the detail tier; 2048 for close-ups or desktop.
Resizing is a script, see optimize.md.

## Finishes by script
`add_finishes` changes colour only. For finishes with their own roughness, metal or textures,
build the materials in `change_model` and record them as glTF variants. Only through these
operators: assigning the variant data directly crashed Blender.

```python
prefs = bpy.context.preferences.addons["io_scene_gltf2"].preferences
prefs.KHR_materials_variants_ui = True      # registers the variant data
sc = bpy.data.scenes[0]
meshes = common.mesh_objects()
current = {o: [s.material for s in o.material_slots] for o in meshes}
walnut = common.material("M_Wood_Walnut", (0.09, 0.05, 0.025), roughness=0.4)   # linear values
finishes = [
    ("Original", current),
    ("Walnut", {o: [walnut if m and m.name == "M_Wood_Pine" else m for m in mats]
                for o, mats in current.items()}),
]
for i, (name, per_obj) in enumerate(finishes):
    bpy.ops.scene.gltf2_variant_add()
    sc.gltf2_KHR_materials_variants_variants[i].name = name
    sc.gltf2_active_variant = i
    for o, mats in per_obj.items():
        for slot, m in zip(o.material_slots, mats):
            slot.material = m
        bpy.context.view_layer.objects.active = o
        bpy.ops.scene.gltf2_assign_to_variant()
for o, mats in current.items():             # the look shown by default
    for slot, m in zip(o.material_slots, mats):
        slot.material = m
```
Same slots and UVs for every finish. Finishes survive later `change_model` scripts and the `web`
and `lods` exports; look and check `inspect_model` all the same.

## Before any export
- Transforms applied, origin at the base, size right in metres.
- Normals outward, no fused edges, no empty material slot, no missing texture.
- Material audit passed (review-asset/references/validation-checklist.md): no unbaked procedurals.
- Names follow the convention if the game refers to them.

## After an export
- Size: a raw GLB under 30 MB, a web copy under 5 MB; say so if not.
- Apollo does not run the Khronos glTF validator; do not claim it passed.
- Runtime code that refers to mesh or clip names: the glTF name can differ (dots dropped, spaces
  become underscores by some loaders). Confirm names with `inspect_model`.
- Skinned meshes parented under the armature raise `NODE_SKINNED_MESH_NON_ROOT` in validators; it
  is Blender's default.
- A clip keeps its own frame rate: a script on an animated model sets
  `bpy.context.scene.render.fps` to the clip's rate (30 for Apollo's preset motions) before it
  touches the animation. At the default 24 a 30 fps walk was resampled and its locked feet slid
  6.5 mm/s instead of 1.1. `inspect_model` shows the rate.
