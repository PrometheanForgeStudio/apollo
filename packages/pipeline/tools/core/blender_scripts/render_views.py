"""Render a model from four sides. Run by Blender.

Args (JSON): input, outputs {name: png} (a name is a side, or a number of degrees), size, elevation
(degrees), transparent, lens ("perspective" or
"orthographic"), report. The front is the side the model faces in glTF.
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import common  # noqa: E402

# Degrees about the upright axis from the front, which Blender's glTF import puts towards -Y.
TURNS = {"front": 0, "right": 90, "back": 180, "left": 270}

a = common.args()
size = int(a.get("size") or 512)
elevation = math.radians(float(a.get("elevation") or 0))
common.empty_scene()
bpy.ops.import_scene.gltf(filepath=a["input"])
common.drop_bone_shapes()
objs = common.mesh_objects()
if not objs:
    raise SystemExit("the GLB has no mesh")
lo, hi = common.bounds(objs)
center = (lo + hi) / 2
radius = max((hi - lo).length / 2, 0.025)
scene = bpy.context.scene

cam = bpy.data.cameras.new("view_cam")
cam_obj = bpy.data.objects.new("view_cam", cam)
distance = radius / math.sin(cam.angle / 2) * 1.02
if a.get("lens") == "orthographic":
    cam.type = "ORTHO"
    cam.ortho_scale = radius * 2.04
cam.clip_start, cam.clip_end = distance / 100, distance * 4
scene.collection.objects.link(cam_obj)
scene.camera = cam_obj

world = bpy.data.worlds.new("view_world")
world.use_nodes = True
background = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
background.inputs["Color"].default_value = (0.8, 0.8, 0.82, 1.0)
background.inputs["Strength"].default_value = 0.8
scene.world = world
sun = bpy.data.lights.new("view_sun", "SUN")
sun.energy = 2.0
lamp = bpy.data.objects.new("view_sun", sun)
scene.collection.objects.link(lamp)

scene.view_settings.view_transform = "Standard"
scene.render.resolution_x = scene.render.resolution_y = size
scene.render.resolution_percentage = 100
scene.render.film_transparent = bool(a.get("transparent", True))
scene.render.image_settings.file_format = "PNG"
for name, path in a["outputs"].items():
    turn = math.radians(TURNS[name] if name in TURNS else float(name))
    direction = Vector((math.sin(turn) * math.cos(elevation), -math.cos(turn) * math.cos(elevation),
                        math.sin(elevation)))
    cam_obj.location = center + direction * distance
    cam_obj.rotation_euler = (center - cam_obj.location).to_track_quat("-Z", "Y").to_euler()
    # The light goes with the camera, a little above it, so that every side is lit alike.
    lamp.rotation_euler = (direction + Vector((0, 0, 0.7))).normalized().to_track_quat("Z", "Y").to_euler()
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
common.write_report(a["report"], {"blender": bpy.app.version_string, "size_px": size,
                                  "size_m": [round(v, 5) for v in (hi - lo)]})
