"""Lighter copies of one model for distance: LOD1 at half the triangles, LOD2 at a quarter.

    blender -b --factory-startup --python-exit-code 1 --python lods.py -- model.glb out_folder
"""

import sys
from pathlib import Path

import bpy

model, folder = sys.argv[-2], Path(sys.argv[-1])
folder.mkdir(parents=True, exist_ok=True)
for level, ratio in ((1, 0.5), (2, 0.25)):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=model)
    for obj in [o for o in bpy.context.scene.objects if o.type == "MESH"]:
        if obj.data.shape_keys:
            print(f"lods: {obj.name} has shape keys and is kept whole")
            continue
        modifier = obj.modifiers.new("lod", "DECIMATE")
        modifier.ratio = ratio
        modifier.use_collapse_triangulate = True
        # Before the armature, so that the skin is applied to the lighter mesh.
        obj.modifiers.move(len(obj.modifiers) - 1, 0)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    out = folder / f"lod{level}.glb"
    bpy.ops.export_scene.gltf(filepath=str(out), export_format="GLB")
    triangles = 0
    for obj in bpy.context.scene.objects:
        if obj.type == "MESH":
            obj.data.calc_loop_triangles()
            triangles += len(obj.data.loop_triangles)
    print(f"lods: lod{level} {triangles} triangles")
