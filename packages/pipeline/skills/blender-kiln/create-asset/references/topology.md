# Topology

Adapted from blender-kiln.

## Clean mesh
- No open holes unless designed (a leaf, a cloth). No faces inside the volume. No overlapping faces.
- No edge shared by more than two faces. No zero-area faces. No loose or doubled vertices.
- Normals face outward: `bmesh.ops.recalc_face_normals(bm, faces=bm.faces)`.
- **Quads** for anything that deforms (characters, animated parts): clean edge flow, predictable
  subdivision. **Triangles** are fine for static props: engines triangulate anyway. **N-gons**:
  avoid.
- Edge loops follow muscle and joint lines on characters: eyes, mouth, shoulders, elbows, knees.
  Poles (vertices with 3 or 5+ edges) stay away from deforming areas; prefer 5-edge poles to 3-edge
  ones. The ring where a limb joins the body always carries a few: those are unavoidable.
- Round parts: 16 sides or more round a tube, 32 or more round a large turned body, shaded smooth.
- A part that joins another **enters** it (by at least its own radius or thickness). Parts that only
  touch at a point look detached.

## Triangle budgets (soft, never a hard cap)

| Tier | Hero or character | Prop / furniture | Background |
|---|---|---|---|
| lightweight | 3–8K | 300–1.5K | 50–300 |
| balanced | 8–20K | 1.5–5K | 300–1.5K |
| detailed | 20–80K | 5–15K | 1.5–5K |

When no tier is set, by platform:

| Platform | Hero / character | Prop | Background |
|---|---|---|---|
| Web | 5–15K | 500–3K | 100–500 |
| Mobile | 10–25K | 1–5K | 200–1K |
| Console / PC | 50–150K+ | 5–30K | 1–10K |
| VR / AR | 10–30K | 1–5K | 200–2K |
| Unreal Nanite | millions | millions | millions |

**The tier wins over the platform table.** A brief asking for the best quality or no triangle limit
is detailed (or custom), and gets no reduction proposed below twice its top: the limit is lifted.
Up to twice a tier's top is fine when the triangles show (round parts, wires): report the count and
where it goes in one line. Past twice, propose a reduction and wait.

Say the budget to `import_project_model` with `max_triangles` (default 20000): it only
changes what is reported.

## Reducing (only after the person agrees)

The earlier version stays, so compare both with `view_model`.

- Modes: **collapse** (general, keeps the shape), **un-subdivide** (regular grids), **planar** (flat
  surfaces). Several gentle passes beat one aggressive one.
- **Thin parts are never decimated** — wires, bails, loops, anything an order of magnitude thinner
  than the body. Rebuild them as curves with a round bevel; decimate the body only.
- After decimating, compare open and non-manifold edge counts (`inspect_model`) with before, and
  look at a close-up of every thin part. More than before is a failed decimation: undo it, never
  split fused edges to hide them.
- On a closed shell (after a voxel remesh) Blender's Collapse stays closed; other simplifiers have
  left open edges. When Collapse at the tier's top damages thin parts, decimate less (up to twice the
  top) or rebuild those parts.

```python
target = 5000                                    # triangles you were given
for o in common.mesh_objects():
    now = common.triangles([o])
    if now <= target:
        continue
    m = o.modifiers.new("Decimate", "DECIMATE")
    m.decimate_type = "COLLAPSE"
    m.ratio = target / now
    common.select_only([o])
    bpy.ops.object.modifier_apply(modifier=m.name)
    print(o.name, now, "->", common.triangles([o]))
```

Apply the modifier yourself, as above: a modifier left on a rigged model is not applied at export.
Planar: `m.decimate_type = "DISSOLVE"; m.angle_limit = 0.087` (radians). Un-subdivide:
`m.decimate_type = "UNSUBDIV"; m.iterations = 2`.

A whole cleanup-and-reduce run without Blender work: `propose_run(asset_id, "prop-3d", {"source":
"import", "path": "<model file>", "cleanup": "decimate", "max_triangles": 5000})`. It **joins every
object into one** (no moving parts afterwards), merges, recalculates normals, decimates, and leaves a
rigged model's geometry untouched. `cleanup` `rebuild` / `quads` make a new sealed surface and bake
the textures onto it.

## Levels of detail

| LOD | Share of LOD0 | Distance |
|---|---|---|
| LOD0 | 100% | 0–10 m |
| LOD1 | 50% | 10–25 m |
| LOD2 | 25% | 25–50 m |
| LOD3 | 10–12% | 50–100 m |

`export_model(asset_id, version, "lods")` writes the model with 50% and 25% copies. For three levels
(with a normal map baked onto each) run prop-3d with `"lods": "3"` (`propose_run`, above).

## After AI generation or a scan

In this order: merge by distance, recalculate normals, remove loose geometry, apply transforms, check
the count against the tier, decimate if the person agrees, put the origin at the base.

## Merging vertices and keeping the shading

A GLB splits vertices along every hard edge and UV seam. A plain merge throws the hard edges away
and a faceted low-poly model turns smooth (measured on a low-poly cat: 26.7% of corners read smooth
before, **94.5%** after a plain merge, 26.7% with the normals kept). Apply transforms first — the
distance is in mesh units; on a model imported at scale 100, 108 of 928 faces were lost to a merge of
0.0001. Then give each face corner its old normal back:

```python
import numpy as np

def weld_keep_shading(obj, dist=1e-4):
    """Apply transforms, merge doubles, keep the shading the split edges carried."""
    common.select_only([obj])
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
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
    else:   # a face collapsed: do not put normals on the wrong corners
        print("weld:", len(centres) - len(me.polygons), "face(s) collapsed, shading not restored")
    return merged

for o in common.mesh_objects():
    print(o.name, "merged", weld_keep_shading(o))
```

**Never merge a closed model built for print**: at print size a 0.1 mm merge eats real geometry (a
pumpkin built closed passed the print check as built and failed after this one step). Repairing a
mesh for print, merge at 1e-6 m at most.

## Sharp edges after cuts

Smooth shading across a boolean cut lights over the edge and it reads as a staircase. Mark edges
over 35 degrees sharp, **after the last boolean**, and count: 0 on an object with cuts is the bug.

```python
import math
for o in common.mesh_objects():
    bm = bmesh.new(); bm.from_mesh(o.data)
    n = 0
    for e in bm.edges:
        sharp = len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(35)
        e.smooth = not sharp
        n += sharp
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(o.data); bm.free()
    print(o.name, "sharp edges", n)
```

(`bpy.ops.object.shade_smooth_by_angle` marked no edge at all when run headless: set them on the
mesh, as above.) Then look at every cut edge up close.
An imported model's vertices are split along its hard edges, so the count reads 0 there too: merge
first (`weld_keep_shading`, above).
