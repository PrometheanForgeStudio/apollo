# 3D printing

Adapted from blender-kiln.

## Scope
Good for decorative objects and stylised figures. For a part that carries a load, a lid that must
close, or sizes to a tenth of a millimetre, say that a CAD tool is the right choice. A scripted
model does not reach a realistic likeness of a real person or animal: say so before starting.

## Rules
1. Real size. 1 unit = 1 m, so 80 mm is 0.08.
2. Every part is a closed solid. No planes, no one-sided shells (use a Solidify modifier).
3. One volume. Parts **overlap** by at least a wall; never only touch. Join with an EXACT boolean
   union, or join and voxel remesh. Never the MANIFOLD solver: it can lose most of the object.
4. Walls 1.2 mm FDM, 0.8 mm resin. Free pins and bars 2 mm FDM, 1 mm resin.
5. Flat base on Z = 0. A part that would start in mid-air is printed apart or given support.
6. Overhangs past 45 degrees are reshaped (chamfer, cone) or need supports. Flat ceilings wider
   than about 10 mm sag.
7. No colour or texture in an STL. Letters and patterns are geometry, at least 0.6 mm deep FDM,
   0.3 mm resin.
8. Enough segments that curves show no facets.

## Voxel remesh
```python
obj = common.join(common.mesh_objects())      # parts already overlap
common.select_only([obj])
obj.data.remesh_voxel_size = 0.0002           # 0.2 mm
obj.data.remesh_voxel_adaptivity = 0.0
bpy.ops.object.voxel_remesh()
common.origin_to_base(obj)
```
It removes materials and UVs and makes very many triangles. Do it last, and only for a print:
use `duplicate_model` first so the game or web model is not replaced.

## Check
`check_model(asset_id, version, "print")`. It must have no open or non-manifold edges, consistent
normals and no floating part. Report thin walls and overhangs with their numbers. A pass means
it should slice, not that a print was tried.

## Hand over
Give the size the model was made for. Warn that shrinking it in the slicer thins every wall.
Say if it needs supports or a brim, if the check says so.
