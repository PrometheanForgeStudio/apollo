# Validation checklist

Adapted from blender-kiln.

## What Apollo checks by itself
The `validate` stage of a version (see `show_asset`):

| Check | Severity |
|---|---|
| Readable GLB, no structural errors, has triangles, no NaN positions | error |
| Self-contained: no external images | error |
| UVs on every primitive when textured (warning when not textured) | error |
| Height 0.01 to 100 m, or within 5 % of a target height | error |
| Required glTF extensions supported | error |
| Triangles within the budget (20,000 unless `max_triangles` says) | warning: report, never a reason alone to destroy detail |
| Normals present, materials assigned | warning |
| Textures at most `max_texture_px` (2048) and power of two | warning |
| Sits on the floor, centred on the origin | warning |

A version brought in as a file is checked the same way, but nothing stops it.

## Report to the person
| Check | From | Say it when |
|---|---|---|
| Triangles against the detail tier (create-asset/references/topology.md) | `show_asset`, `inspect_model` | above the tier's top: note; past twice it: warn and propose a reduction |
| Size, and the usual height of the thing (chair 0.85 m, table 0.75 m, door 2.1 m, person 1.75 m) | `inspect_model` | clearly wrong |
| On the ground, centred | `validate` | off |
| Texture sizes: 1024 for web, 2048 for desktop or console | `inspect_model` | above the target |
| Draco or WebP on what ships to the web | the export you made | missing |
| Licences | `show_asset` | CC-BY: credit; non-commercial or unknown: warn |
| Likeness to the reference | `check_model` fidelity | ranked gaps |

## Read-only first
`inspect_model` gives objects, triangles, open and non-manifold edges, separate pieces, UVs,
materials, textures, bones and clips without an approval. Run it before changing anything, and
use its names.

- **Fused edges** (more than two faces) are always a defect: parts welded into internal faces,
  invisible in renders, and glTF validators pass them.
- **Open edges** are fine on a leaf or cloth; a defect for printing or physics. On an imported
  model they also count split hard edges, so a high number alone is not a hole.

## Cleanup (in Blender)
Order: weld keeping shading, recalculate normals, remove loose, dissolve degenerate, check fused
edges, apply transforms, origin at base, check size, names, purge orphans, material check, triangle
count. Run it in Blender and import the result (change-asset skill); then look at it. The code below
welds, cleans and measures; the steps for origin, empty slots and unused data are in change-asset
`references/import-cleanup.md`.

**For a print** skip welding and dissolving on a model built closed (a 0.1 mm merge breaks real
geometry: a pumpkin passed the print check before and failed after); on a repair merge at 1e-6 m
at most. The print check is the count, and a print is not decimated to a screen budget. Run
`check_model(..., "print")` on the version before and after a cleanup: a change that turns PASS
into FAIL is not kept (go on from the earlier version) and is logged.

A glTF import splits edges so that faces can carry their own normals. A plain merge throws those
normals away and the mesh is re-smoothed (measured: share of bent corners 26.7 % -> 94.5 %).
Apply transforms first (the distance is in the mesh's own units), then give each corner its old
normal back:

```python
import numpy as np

def weld_keep_shading(obj, dist=1e-4):
    common.apply_transforms([obj])
    me = obj.data
    corners = np.empty(len(me.loops) * 3)
    me.loops.foreach_get("normal", corners)
    centres = np.array([p.center[:] for p in me.polygons])
    bm = bmesh.new(); bm.from_mesh(me)
    before = len(bm.verts)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)
    merged = before - len(bm.verts)
    bm.to_mesh(me); bm.free()
    if len(me.polygons) == len(centres) and np.allclose(
            centres, [p.center[:] for p in me.polygons], atol=dist * 10):
        me.normals_split_custom_set(corners.reshape(-1, 3).tolist())
    else:
        print(f"weld: {len(centres) - len(me.polygons)} face(s) collapsed, shading not restored")
    return merged

for o in common.mesh_objects():
    print(o.name, "merged", weld_keep_shading(o))
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.dissolve_degenerate(bm, dist=1e-6, edges=bm.edges[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    print(o.name, "fused", sum(len(e.link_faces) > 2 for e in bm.edges),
          "open", sum(len(e.link_faces) == 1 for e in bm.edges))
    bm.to_mesh(o.data); bm.free()
bpy.context.view_layer.update()
lo, hi = common.bounds(common.mesh_objects())
print("size", [round(v, 3) for v in hi - lo], "lowest z", round(lo.z, 4))
```
`dissolve_degenerate` and welding are for cleanup of imports; do not run them on a rigged model
without checking the weights after (`inspect_model`: bones that move nothing). `remove_doubles`
with shape keys present moves them; leave such meshes alone.

## Before export: material audit
Only Principled BSDF values and image textures survive glTF. Run at the end of a build script:

```python
LOST = {"TEX_NOISE", "TEX_VORONOI", "TEX_WAVE", "TEX_MUSGRAVE", "TEX_MAGIC", "TEX_CHECKER",
        "TEX_GRADIENT", "TEX_BRICK", "TEX_WHITE_NOISE", "VALTORGB", "SHADERTORGB", "MIX_SHADER"}
for m in bpy.data.materials:
    if not m.node_tree or not m.users:
        continue
    nodes = m.node_tree.nodes
    warn = [f"{n.type} {n.name}: lost or changed on export, bake or remove"
            for n in nodes if n.type in LOST]
    if not any(n.type == "BSDF_PRINCIPLED" for n in nodes):
        warn.append("no Principled BSDF")
    warn += [f"{n.name}: empty image node" for n in nodes if n.type == "TEX_IMAGE" and not n.image]
    warn += [f"texture {n.image.name} is {tuple(n.image.size)}, over 2048"
             for n in nodes if n.type == "TEX_IMAGE" and n.image and max(n.image.size) > 2048]
    if warn:
        print(m.name, warn)
for o in common.mesh_objects():
    empty = [i for i, s in enumerate(o.material_slots) if s.material is None]
    if empty or not o.material_slots:
        print(o.name, "empty slots", empty or "no material")
```
The audit lists nodes, not maps: maps glTF cannot carry (ambient occlusion on its own,
displacement, packed ARM) are dropped silently, see finish-asset `references/texturing.md`.

## Names
`SM_Name` object and `SM_Name_Mesh` data for props (create-asset/references/naming.md); ask before
renaming what the game already refers to. Then purge what nothing uses:
`bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)`.
