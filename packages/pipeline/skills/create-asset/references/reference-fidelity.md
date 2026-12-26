# Working from a reference image

Adapted from blender-kiln. Your script cannot open the image: you read it with
`view_reference(asset_id)` and type what you measured into the script.

## 1. Inventory before modelling
List every detail that makes the object what it is, the part it belongs to, and how parts meet
("inserted", "hooked", "resting").

## 2. Settle what one image cannot say
- Real size: ask, or assume the usual size and say so.
- Camera angle: a photo from above shows circles as ellipses. Do not copy that into the shape.
- Back and underside: keep unseen sides plain and closed. Add no opening or ornament that the
  image does not show. Background seen through a hole is not a view of the back.

## 3. Proportions
Take each part's height and width as a fraction of the whole height, read from the image. Put
these numbers at the top of the script as variables. Count repeated elements.

## 4. Colours
One material per physical material. Read each region's colour from a lit area, then convert to
linear (see uv-materials.md).

## 5. Parts attached
Print parts that float more than 0.5 mm from every other one (read it in the run log):
```python
from mathutils.bvhtree import BVHTree
objs = common.mesh_objects()
bpy.context.view_layer.update()
data = []
for o in objs:
    bm = bmesh.new(); bm.from_mesh(o.data); bm.transform(o.matrix_world)
    data.append((o.name, BVHTree.FromBMesh(bm), [v.co.copy() for v in bm.verts])); bm.free()
for i, (name, _, points) in enumerate(data):
    others = [tree for j, (_, tree, _) in enumerate(data) if j != i]
    if others:
        gap = min(tree.find_nearest(p)[3] for tree in others for p in points)
        if gap > 0.0005:
            print("floating", name, round(gap * 1000, 1), "mm")
```
Run it before joining. It can miss a part that enters another without any vertex nearby, or
flag one that only crosses it: confirm in the render.

## 6. Compare
`check_model(asset_id, version, "fidelity")`, then look at both images.
- Fix large gaps (a wrong or missing part, a width clearly off). Do not chase the score: the
  camera and light of the photo are unknown.
- Brightness numbers depend on light. Treat them as warnings.
- Thin wires and open frames score badly even when right: judge them by eye.
- At most **two** rounds of reshaping toward the image. A part that is off-centre or floating is
  a building error: fix it at any time.
- If the check refuses the image (for example, no transparent background), tell the person.
