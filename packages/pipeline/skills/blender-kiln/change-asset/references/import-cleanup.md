# A model brought in: check and clean

Adapted from blender-kiln. For a downloaded, generated, scanned or imported model.

## 1. Look first
`inspect_model(asset_id, version)` and `view_model` before any script (a file not yet in the library:
`inspect_project_model(path)`). Note:

- **Scale.** Are the dimensions real ones? A chair 0.002 m or 90 m tall is a unit mistake. A generated
  mesh is always about 1 m tall. Ask the size when it cannot be known.
- **Names**: renamed to the convention in the first cleanup script (create-asset skill,
  `references/naming.md`); ask first if the model is already used.
- Triangles against the tier, textures and their sizes, materials, UVs, open and non-manifold edges,
  separate pieces, bones and clips.

Say the findings and what you propose to change. Removing or reducing anything needs a yes.

## 2. Pose, for something that will be rigged

The angle of the arms decides the rig. `inspect_model` reports how far the upper arms are from level
on a rigged model; an unrigged humanoid is measured from its mesh:

```python
import math
import numpy as np
pts = np.array([tuple(o.matrix_world @ v.co) for o in common.mesh_objects() for v in o.data.vertices])
H = pts[:, 2].max() - pts[:, 2].min(); z0 = pts[:, 2].min()
hands = pts[pts[:, 0] > np.percentile(pts[:, 0], 99)].mean(axis=0)     # the outermost tips on +X
chest = pts[(pts[:, 2] > z0 + 0.60 * H) & (pts[:, 2] < z0 + 0.75 * H)]
shoulder = (np.percentile(np.abs(chest[:, 0]), 50), z0 + 0.72 * H)
angle = math.degrees(math.atan2(hands[2] - shoulder[1], hands[0] - shoulder[0]))
print("arm angle from level (degrees)", round(angle, 1))
```

The shoulder is estimated at 72% of the height, which is wrong for a big head (cartoon figure). Then
find the arm in sections: cut at 1% steps of height, take the clusters in X, and follow the cluster
that separates from the torso; its first section gives the shoulder, its furthest the hand.

```python
import numpy as np
pts = np.array([tuple(o.matrix_world @ v.co) for o in common.mesh_objects() for v in o.data.vertices])
z0, H = pts[:, 2].min(), np.ptp(pts[:, 2])
for i in range(20, 90, 2):
    band = pts[(pts[:, 2] >= z0 + i / 100 * H) & (pts[:, 2] < z0 + (i + 2) / 100 * H), 0]
    if not len(band):
        continue
    xs = np.sort(band[band > 0])
    if not len(xs):
        continue
    gaps = np.where(np.diff(xs) > 0.03 * H)[0]
    starts = np.r_[xs[0], xs[gaps + 1]]; ends = np.r_[xs[gaps], xs[-1]]
    print(f"height {i}%:", [(round(float(a / H), 2), round(float(b / H), 2)) for a, b in zip(starts, ends)])
```

**A big head (over a third of the height, a chibi): a slice across the chest is the head**, and an
estimate from it reads a true T-pose as −54°. Measure the arm itself, between two sections of it near
the hand's height:

```python
import math
import numpy as np
pts = np.array([tuple(o.matrix_world @ v.co) for o in common.mesh_objects() for v in o.data.vertices])
H = np.ptp(pts[:, 2])
hand = pts[np.argmax(pts[:, 0])]
def section(a, b):
    q = pts[(pts[:, 0] >= a * hand[0]) & (pts[:, 0] <= b * hand[0]) & (np.abs(pts[:, 2] - hand[2]) < 0.15 * H)]
    return q.mean(axis=0)
inner, outer = section(0.55, 0.65), section(0.85, 0.95)     # assumes the model is centred on x = 0
print("arm angle", round(math.degrees(math.atan2(outer[2] - inner[2], outer[0] - inner[0])), 1))
```

On a figure with ordinary proportions a T-pose also shows in the silhouette: **wingspan ≈ height**
(a converted 1.69 m body measured 1.68 m across).

| Angle from level | Pose |
|---|---|
| within ±15° | T-pose |
| −15° to −45° | A-pose |
| below −45° | arms down (I-pose) |

A humanoid not in T-pose is converted before or while rigging: see the animate-asset skill.

## 3. Cleanup order

In one script: merge doubles keeping the shading → normals outward → loose geometry → degenerate
faces → transforms → origin → empty slots and unused data.

```python
import numpy as np

def weld_keep_shading(obj, dist=1e-4):
    common.select_only([obj])
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    me = obj.data
    corners = np.empty(len(me.loops) * 3); me.loops.foreach_get("normal", corners)
    centres = np.array([p.center[:] for p in me.polygons])
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)
    bm.to_mesh(me); bm.free()
    if len(me.polygons) == len(centres) and np.allclose(
            centres, [p.center[:] for p in me.polygons], atol=dist * 10):
        me.normals_split_custom_set(corners.reshape(-1, 3).tolist())
    else:
        print(obj.name, "faces collapsed: shading not restored")

common.apply_transforms(common.mesh_objects())          # static models only
for o in common.mesh_objects():
    weld_keep_shading(o)
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=bm.edges)
    fused = sum(len(e.link_faces) > 2 for e in bm.edges)
    bm.to_mesh(o.data); bm.free()
    for i in reversed(range(len(o.material_slots))):
        if not o.material_slots[i].material:
            o.data.materials.pop(index=i)
    print(o.name, "loose removed", len(loose), "edges with more than two faces", fused,
          "triangles", common.triangles([o]))
lo, hi = common.bounds(common.mesh_objects())
for o in common.mesh_objects():
    o.location -= mathutils.Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
common.apply_transforms(common.mesh_objects())
bpy.data.orphans_purge(do_recursive=True)
for img in bpy.data.images:
    if img.source == "FILE" and not img.has_data:
        print("image without pixels", img.name)
```

- **Edges shared by more than two faces must be 0.** Find their cause; never split them to hide them.
- **Print**: no merge at 1e-4 and no degenerate dissolve (merge at 1e-6 m at most), no decimate.
- **A rigged model**: no `transform_apply`, no join, no origin move; merge only with care and check
  the weights after (`inspect_model`: bones that move nothing).
- **Thin parts are rebuilt, never decimated** (below). Compare open and non-manifold edges before and
  after; more than before is a failed reduction: undo it, never split the fused edges to hide them.
- Materials: only the Principled BSDF with values and images survives; check for procedural nodes,
  and data maps set to Non-Color (create-asset skill, `references/uv-materials.md`).

### Thin parts

Wires, bails, loops, straps: anything an order of magnitude thinner than the body. A simplifier
breaks them whatever the budget, and silhouette scores do not see the holes it leaves. Decimate the
body only and rebuild each thin part as a curve along the high-poly's centreline with a round bevel.
Read the centreline and radius off the old part (slices along it), then:

```python
old = bpy.data.objects["SM_Bail"]                     # the thin part, by its inspected name
R, Z = 0.1, 0.2
points = [(R * math.cos(math.pi * i / 12), 0.0, Z + R * math.sin(math.pi * i / 12)) for i in range(13)]
radius = 0.004                                        # replace points and radius with what you measured

curve = bpy.data.curves.new("thin", "CURVE")
curve.dimensions, curve.bevel_depth, curve.bevel_resolution, curve.use_fill_caps = "3D", radius, 2, True
curve.resolution_u = 2
spline = curve.splines.new("BEZIER")
spline.bezier_points.add(len(points) - 1)
for point, co in zip(spline.bezier_points, points):
    point.co = co
    point.handle_left_type = point.handle_right_type = "AUTO"
new = bpy.data.objects.new(old.name + "_rebuilt", curve)
bpy.context.collection.objects.link(new)
common.select_only([new])
bpy.ops.object.convert(target="MESH")
new = bpy.context.object
for material in old.data.materials:
    new.data.materials.append(material)
name = old.name
bpy.data.objects.remove(old, do_unlink=True)
new.name = name
print(name, "rebuilt, triangles", common.triangles([new]))
```

`import math` at the top. Then look at a close render of every thin part (`view_model(..., close=[...])`).
If reducing the body to the tier's top damages it, reduce less (up to twice the top) and say why.

## 4. Heavy meshes

For a static, single-material heavy mesh (scan, generated), a pipeline run is better than a script:
`propose_run(asset_id, "prop-3d", {"source": "import", "path": "<the GLB>", "cleanup": "auto" |
"rebuild" | "quads" | "decimate", "max_triangles": ...})`. It joins the meshes and records the licence
you give it (`licence`). `quads` (QuadriFlow) gives an even quad flow for a creature that will bend;
`rebuild` makes a sealed surface. Both bake the old textures onto the new surface. It waits for the
person's approval like any run.

On a closed shell (after a voxel remesh) Blender's Collapse decimation keeps it closed where an
aggressive simplifier does not: one 115,600-triangle shell reduced to 5,400 had 0 open and 0
non-manifold edges with Collapse; meshoptimizer stalled at 13,900, or reached it with 54 non-manifold
and 35 open edges.

## 5. After
A print that was repaired (union, remesh, reduction): `check_model(asset_id, new_version, "print",
against_version=<the version repaired from>)`, because a sealed, sliceable result can have lost most
of the object. Look (two opposite sides, the underside), `inspect_model` again, and report before → after:
dimensions, triangles, open edges, what was removed. Log it with the licence and source.
