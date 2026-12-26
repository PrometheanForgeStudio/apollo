"""A smaller copy of one model for the web: WebP textures and Draco-compressed meshes.

    blender -b --factory-startup --python-exit-code 1 --python web_copy.py -- model.glb out.glb
"""

import sys

import bpy

model, out = sys.argv[-2:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=model)
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_image_format="WEBP",
                          export_image_quality=85, export_draco_mesh_compression_enable=True)
