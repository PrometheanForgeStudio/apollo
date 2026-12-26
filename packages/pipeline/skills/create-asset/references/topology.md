# Topology

Adapted from blender-kiln.

## Clean mesh
- No open holes unless designed (a leaf, a cloth). No faces inside the volume.
- No edge shared by more than two faces. No zero-area faces. No loose vertices.
- Normals face outward: `bmesh.ops.recalc_face_normals(bm, faces=bm.faces)`.
- Quads for parts that bend. Triangles are fine for static props. Avoid large n-gons.
- Round parts: 16 sides or more round a tube, 32 or more round a large turned body.

## Triangle budgets (soft, never a hard cap)
| Level | Hero or character | Prop | Background |
|---|---|---|---|
| lightweight | 3-8K | 300-1.5K | 50-300 |
| balanced | 8-20K | 1.5-5K | 300-1.5K |
| detailed | 20-80K | 5-15K | 1.5-5K |

Up to twice the top is fine when the triangles are visible (round parts, wires). Report the count.
Past twice, propose a reduction and wait. "Best quality, no limit" means do not propose one.

## Reducing (only after the person agrees)
```python
for o in common.mesh_objects():
    m = o.modifiers.new("Decimate", "DECIMATE")   # applied at export
    m.ratio = 0.5
```
Never decimate thin parts. The old version stays, so compare both with `view_model`.

## Merging vertices on an imported model
An imported model has split vertices that carry its hard edges. A plain merge can turn a faceted
model smooth. Do it only when needed (a watertight print, a broken mesh), apply transforms first
(the distance is in mesh units), print how many merged, and look at the result.
```python
for o in common.mesh_objects():
    bm = bmesh.new(); bm.from_mesh(o.data)
    before = len(bm.verts)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    print(o.name, "merged", before - len(bm.verts))
    bm.to_mesh(o.data); bm.free()
```

## Sharp edges after cuts
Smooth shading across a boolean cut looks jagged. Mark edges over 35 degrees sharp:
```python
import math
for o in common.mesh_objects():
    bm = bmesh.new(); bm.from_mesh(o.data)
    for e in bm.edges:
        e.smooth = not (len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(35))
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(o.data); bm.free()
```

## Joined parts
A part that joins another **enters** it (by at least its own radius or thickness). Parts that only
touch at a point look detached.
