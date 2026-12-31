"""Render a thumbnail PNG of a processed GLB. Run by Blender.

Args (JSON): input, output, size (int, default 512), report.

Frames the mesh from a front corner under a soft surround and two suns, and renders a
square PNG with a transparent background.
"""

import math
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
radius = max((hi - lo).length / 2, 0.025)  # of the sphere around the model
scene = bpy.context.scene

cam = bpy.data.cameras.new("thumb_cam")
cam_obj = bpy.data.objects.new("thumb_cam", cam)
direction = Vector((0.6, -0.75, 0.5)).normalized()
distance = radius / math.sin(cam.angle / 2) * 1.02  # the sphere just fills the frame
cam.clip_start, cam.clip_end = distance / 100, distance * 4
cam_obj.location = center + direction * distance
cam_obj.rotation_euler = (center - cam_obj.location).to_track_quat("-Z", "Y").to_euler()
scene.collection.objects.link(cam_obj)
scene.camera = cam_obj

# A soft grey surround: without one, metal and shadowed sides come out black.
world = bpy.data.worlds.new("thumb_world")
world.use_nodes = True
background = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
background.inputs["Color"].default_value = (0.8, 0.8, 0.82, 1.0)
background.inputs["Strength"].default_value = 0.8
scene.world = world

# Key from over the camera's left shoulder, a weaker fill from the right.
for name, energy, towards in (("key", 2.5, (0.2, -0.7, 0.75)), ("fill", 1.0, (0.9, -0.2, 0.25))):
    light = bpy.data.lights.new(f"thumb_{name}", "SUN")
    light.energy = energy
    obj = bpy.data.objects.new(f"thumb_{name}", light)
    obj.rotation_euler = Vector(towards).normalized().to_track_quat("Z", "Y").to_euler()
    scene.collection.objects.link(obj)

scene.view_settings.view_transform = "Standard"  # show the colours the textures hold
scene.render.resolution_x = size
scene.render.resolution_y = size
scene.render.resolution_percentage = 100
scene.render.film_transparent = True
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = str(a["output"])
bpy.ops.render.render(write_still=True)
common.write_report(a["report"], {"blender": bpy.app.version_string, "size_px": size,
                                  "size_m": [round(v, 5) for v in (hi - lo)]})
