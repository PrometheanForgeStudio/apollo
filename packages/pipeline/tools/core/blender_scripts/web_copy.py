"""A smaller copy of one model for the web: WebP textures and Draco-compressed meshes. Textures that
hold the same bytes are written once, and what nothing uses is left out.

    blender -b --factory-startup --python-exit-code 1 --python web_copy.py -- model.glb out.glb [max_px]

With max_px, no texture is wider or taller than that.
"""

import hashlib
import sys

import bpy

model, out, *limit = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=model)

first: dict = {}
for image in list(bpy.data.images):
    if not image.packed_file:
        continue
    # The colour space too: the same bytes read as colour and as data are two textures.
    key = (hashlib.sha256(image.packed_file.data).digest(), image.colorspace_settings.name)
    if key in first:
        image.user_remap(first[key])
        bpy.data.images.remove(image)
    else:
        first[key] = image

if limit:
    most = int(limit[0])
    for image in first.values():
        wide, high = image.size
        if max(wide, high) > most:
            ratio = most / max(wide, high)
            image.scale(max(1, round(wide * ratio)), max(1, round(high * ratio)))
            image.pack()    # the exporter reads the packed bytes, not the scaled pixels

bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_image_format="WEBP",
                          export_image_quality=85, export_draco_mesh_compression_enable=True)
