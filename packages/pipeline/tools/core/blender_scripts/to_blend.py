"""A model as a .blend file, to open and go on with in Blender.

    blender -b --factory-startup --python-exit-code 1 --python to_blend.py -- model.glb out.blend
"""

import sys

import bpy

model, out = sys.argv[-2:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=model)
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
