"""One downloaded glTF or GLB as a single GLB.

    blender -b --factory-startup --python-exit-code 1 --python to_glb.py -- model.gltf out.glb
"""

import sys

import bpy

model, out = sys.argv[-2:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=model)
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_yup=True)
