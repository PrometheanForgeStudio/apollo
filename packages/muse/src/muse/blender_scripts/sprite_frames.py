"""A clip of a model as sprite frames. Run by Blender.

Args (JSON): input, out (a folder), clip (else the first), frames, view, size, elevation, report.
The camera is orthographic and holds still over the whole clip, on a clear background.
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402

import common  # noqa: E402

TURNS = {"front": 0, "right": 90, "back": 180, "left": 270}

a = common.args()
size, count = int(a["size"]), int(a["frames"])
common.empty_scene()
scene = bpy.context.scene
scene.render.fps = 30  # before the import: clips keep their timing
bpy.ops.import_scene.gltf(filepath=a["input"])
common.drop_bone_shapes()
meshes = common.mesh_objects()
moved = [d for o in [*scene.objects, *[m.data.shape_keys for m in meshes if m.data.shape_keys]]
         if (d := o.animation_data)]
names = sorted({t.name for d in moved for t in d.nla_tracks})
clip = a.get("clip") or (names[0] if names else None)
if clip not in names:
    sys.exit(f"sprite_frames: no clip {clip!r}; this model has: {', '.join(names) or 'none'}")
first, last = math.inf, -math.inf
for d in moved:
    d.action = None
    for track in d.nla_tracks:
        track.mute = track.name != clip
        if not track.mute:
            first = min(first, *(s.frame_start for s in track.strips))
            last = max(last, *(s.frame_end for s in track.strips))
# A loop's last frame repeats its first, so the frames stop one step short of it.
step = (last - first) / (count if str(clip).endswith("_loop") else max(count - 1, 1))
frames = [round(first + step * i) for i in range(count)]


def points():
    deps = bpy.context.evaluated_depsgraph_get()
    found = []
    for o in meshes:
        ev = o.evaluated_get(deps)
        mesh = ev.to_mesh()
        found += [ev.matrix_world @ v.co for v in mesh.vertices]
        ev.to_mesh_clear()
    return found


every = []
for frame in frames:
    scene.frame_set(frame)
    every += points()
lo = Vector(min(p[i] for p in every) for i in range(3))
hi = Vector(max(p[i] for p in every) for i in range(3))
centre, radius = (lo + hi) / 2, max((hi - lo).length / 2, 0.025)

turn, up = math.radians(TURNS[a["view"]]), math.radians(float(a["elevation"]))
way = Vector((math.sin(turn) * math.cos(up), -math.cos(turn) * math.cos(up), math.sin(up)))
right = Vector((math.cos(turn), math.sin(turn), 0))
top = way.cross(right)
half = max(max(abs((p - centre).dot(axis)) for p in every) for axis in (right, top))
cam = bpy.data.cameras.new("cam")
cam.type, cam.ortho_scale = "ORTHO", half * 2.04
cam.clip_end = radius * 10
camera = bpy.data.objects.new("cam", cam)
scene.collection.objects.link(camera)
scene.camera = camera
camera.location = centre + way * radius * 4
camera.rotation_euler = (-way).to_track_quat("-Z", "Y").to_euler()
scene.render.engine = "BLENDER_WORKBENCH"
scene.display.shading.light, scene.display.shading.color_type = "STUDIO", "TEXTURE"
scene.view_settings.view_transform = "Standard"
scene.render.resolution_x = scene.render.resolution_y = size
scene.render.film_transparent = True

columns = math.ceil(math.sqrt(count))
rows = math.ceil(count / columns)
sheet = np.zeros((rows * size, columns * size, 4), dtype=np.float32)
for n, frame in enumerate(frames):
    scene.frame_set(frame)
    scene.render.filepath = os.path.join(a["out"], f"frame_{n + 1}.png")
    bpy.ops.render.render(write_still=True)
    image = bpy.data.images.load(scene.render.filepath)
    pixels = np.array(image.pixels[:], dtype=np.float32).reshape(size, size, 4)
    bpy.data.images.remove(image)
    row, column = divmod(n, columns)
    floor = (rows - 1 - row) * size  # Blender's pictures start at the bottom
    sheet[floor:floor + size, column * size:(column + 1) * size] = pixels
made = bpy.data.images.new("sheet", columns * size, rows * size, alpha=True)
made.pixels = sheet.ravel().tolist()
made.filepath_raw, made.file_format = os.path.join(a["out"], "sheet.png"), "PNG"
made.save()
common.write_report(a["report"], {"blender": bpy.app.version_string, "clip": clip, "clips": names,
                                  "frames": count, "columns": columns, "frame_px": size,
                                  "seconds": round((last - first) / 30, 3)})
