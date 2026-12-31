"""One picture as PNG.

    blender -b --factory-startup --python-exit-code 1 --python to_png.py -- picture.webp out.png
"""

import sys

import bpy

picture, out = sys.argv[-2:]
image = bpy.data.images.load(picture)
if not len(image.pixels) or image.pixels[0] is None:   # reading them loads the picture
    raise SystemExit("to_png: the picture cannot be read")
if image.is_float:   # an EXR holds linear light: written as a screen shows it, not as it is stored
    scene = bpy.context.scene
    scene.view_settings.view_transform = "Standard"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    image.save_render(out, scene=scene)
else:
    image.file_format = "PNG"
    image.filepath_raw = out
    image.save()
