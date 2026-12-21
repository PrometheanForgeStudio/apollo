"""Render a thumbnail PNG of a processed GLB. Run by Blender.

Args (JSON): input, output, size (int, default 512), report.

Positions a camera looking at the mesh from a corner, adds a sun light, and
renders a square PNG with a transparent background.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import common  # noqa: E402

a = common.args()
size = int(a.get("size") or 512)
common.empty_scene()
bpy.ops.import_scene.gltf(filepath=a["input"])
objs = common.mesh_objects()
if not objs:
    raise SystemExit("the GLB has no mesh")
lo, hi = common.bounds(objs)
center = (lo + hi) / 2
radius = max((hi - lo).length, 0.05)
cam_dist = radius * 2.2

cam = bpy.data.cameras.new("thumb_cam")
cam_obj = bpy.data.objects.new("thumb_cam", cam)
cam_obj.location = Vector((cam_dist * 0.6, -cam_dist * 0.6, cam_dist * 0.8))
cam_obj.rotation_euler = (center - cam_obj.location).to_track_quat("-Z", "Y").to_euler()
bpy.context.scene.collection.objects.link(cam_obj)
bpy.context.scene.camera = cam_obj

light = bpy.data.lights.new("thumb_light", "SUN")
light.energy = 3.0
light_obj = bpy.data.objects.new("thumb_light", light)
light_obj.location = center + Vector((cam_dist, -cam_dist, cam_dist))
bpy.context.scene.collection.objects.link(light_obj)

scene = bpy.context.scene
scene.render.resolution_x = size
scene.render.resolution_y = size
scene.render.resolution_percentage = 100
scene.render.film_transparent = True
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = str(a["output"])
bpy.ops.render.render(write_still=True)
common.write_report(a["report"], {"blender": bpy.app.version_string, "size_px": size,
                                  "size_m": [round(v, 5) for v in (hi - lo)]})
