"""A model in any format Apollo takes in, as one GLB.

    blender -b --factory-startup --python-exit-code 1 --python to_glb.py -- model.fbx out.glb

An STL says no unit: it is read as millimetres, the usual one for printing. Scripts inside a
.blend file are not run.
"""

import sys
from pathlib import Path

import bpy

model, out = sys.argv[-2:]
kind = Path(model).suffix.lower()
bpy.ops.wm.read_factory_settings(use_empty=True)
if kind == ".blend":
    bpy.ops.wm.open_mainfile(filepath=model, load_ui=False, use_scripts=False)
elif kind == ".fbx":
    bpy.ops.import_scene.fbx(filepath=model)
elif kind == ".obj":
    bpy.ops.wm.obj_import(filepath=model)
elif kind == ".stl":
    bpy.ops.wm.stl_import(filepath=model, global_scale=0.001)
    # The importer keeps the scale on the object: put it into the mesh.
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
elif kind == ".usdz":
    bpy.ops.wm.usd_import(filepath=model)
else:
    bpy.ops.import_scene.gltf(filepath=model)
if not any(o.type == "MESH" for o in bpy.context.scene.objects):
    raise SystemExit("to_glb: the file holds no mesh")
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_yup=True)
