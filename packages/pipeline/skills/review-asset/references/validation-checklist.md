# Validation checklist

Adapted from blender-kiln.

## Before calling a version done
1. Size in metres is right (chair about 0.85 m high, table 0.75 m, door 2.1 m, person 1.75 m).
2. Lowest point at Z = 0, model centred.
3. Normals outward.
4. No fused edges (more than two faces). Open edges only where intended.
5. No empty material slot, no missing texture.
6. Only exportable materials (create-asset/references/uv-materials.md).
7. Names follow the convention.
8. Triangle count reported against the budget.
9. Looked at with `view_model`.
10. Licences of all sources noted.

## Measuring script
It changes nothing, but it can only run inside `change_model`, which needs approval and makes a
version. So add it to the end of a script you are submitting anyway.
```python
bpy.context.view_layer.update()
meshes = common.mesh_objects()
lo, hi = common.bounds(meshes)
print("size", [round(v, 3) for v in hi - lo], "lowest z", round(lo.z, 4))
for o in meshes:
    bm = bmesh.new(); bm.from_mesh(o.data)
    print(o.name, "faces", len(bm.faces),
          "fused", sum(len(e.link_faces) > 2 for e in bm.edges),
          "open", sum(len(e.link_faces) == 1 for e in bm.edges),
          "materials", [s.material.name if s.material else None for s in o.material_slots])
    bm.free()
```
On an imported model "open" counts also the split hard edges, so a high number alone is not a
hole. For printing, trust `check_model(..., "print")`.

`common.bounds` uses bounding boxes: it can read large on a rotated part.
