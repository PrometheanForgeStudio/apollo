"""Frames of one animation clip, side by side, one sheet for each view.

    blender -b --factory-startup --python-exit-code 1 --python clip_frames.py -- model.glb args.json
"""

import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

model, asked = sys.argv[-2:]
a = json.loads(Path(asked).read_text(encoding="utf-8"))
out = Path(a["out"])
AZIMUTH = {"front": 0, "back": 180, "left": -90, "right": 90, "q1": -40, "q2": 40, "q3": 140, "q4": 220}
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=model)
scene = bpy.context.scene
shapes = {pb.custom_shape for o in scene.objects if o.type == "ARMATURE" for pb in o.pose.bones if pb.custom_shape}
meshes = [o for o in scene.objects if o.type == "MESH" and o not in shapes]
for o in shapes:
    o.hide_render = True

# The importer keeps each clip as a track of the same name on everything it moves.
moved = [d for o in [*scene.objects, *[m.data.shape_keys for m in meshes if m.data.shape_keys]]
         if (d := o.animation_data)]
names = sorted({t.name for d in moved for t in d.nla_tracks})
clip = a.get("clip") or (names[0] if names else None)
if clip not in names:
    raise SystemExit(f"FAILED no clip {clip}; this model has: {', '.join(names) or 'none'}")
first, last = math.inf, -math.inf
for d in moved:
    d.action = None
    for track in d.nla_tracks:
        track.mute = track.name != clip
        if not track.mute:
            first = min(first, *(s.frame_start for s in track.strips))
            last = max(last, *(s.frame_end for s in track.strips))
count = max(2, min(12, int(a.get("frames") or 8)))
frames = [round(first + (last - first) * i / (count - 1)) for i in range(count)]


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
centre, span = (lo + hi) / 2, max((hi - lo).length, 1e-3)

RES = 360
scene.render.engine = "BLENDER_WORKBENCH"
scene.render.resolution_x = scene.render.resolution_y = RES
scene.display.shading.light = "MATCAP" if a.get("mode") == "matcap" else "STUDIO"
scene.display.shading.color_type = "SINGLE" if a.get("mode") == "matcap" else "MATERIAL"
cam = bpy.data.cameras.new("cam")
cam.type, cam.ortho_scale = "ORTHO", span * 0.95
camera = bpy.data.objects.new("cam", cam)
scene.collection.objects.link(camera)
scene.camera = camera

columns = min(4, count)
rows = math.ceil(count / columns)
for view in a.get("views") or ["front", "right"]:
    if view not in AZIMUTH:
        raise SystemExit(f"FAILED views of a clip are {', '.join(AZIMUTH)}")
    turn, up = math.radians(AZIMUTH[view]), math.radians(8)
    way = Vector((math.sin(turn) * math.cos(up), -math.cos(turn) * math.cos(up), math.sin(up)))
    camera.location = centre + way * span * 3
    camera.rotation_euler = (-way).to_track_quat("-Z", "Y").to_euler()
    sheet = np.ones((rows * RES, columns * RES, 4), dtype=np.float32)
    for n, frame in enumerate(frames):
        scene.frame_set(frame)
        scene.render.filepath = str(out / "frame.png")
        bpy.ops.render.render(write_still=True)
        image = bpy.data.images.load(str(out / "frame.png"))
        pixels = np.array(image.pixels[:], dtype=np.float32).reshape(RES, RES, 4)
        bpy.data.images.remove(image)
        row, column = divmod(n, columns)
        top = (rows - 1 - row) * RES    # Blender's pictures start at the bottom
        sheet[top:top + RES, column * RES:(column + 1) * RES] = pixels
    made = bpy.data.images.new(view, columns * RES, rows * RES, alpha=True)
    made.pixels = sheet.ravel().tolist()
    made.filepath_raw, made.file_format = str(out / f"clip_{view}.png"), "PNG"
    made.save()
(out / "frame.png").unlink(missing_ok=True)
fps = scene.render.fps / scene.render.fps_base
(out / "clip.json").write_text(json.dumps({"clip": clip, "clips": names, "frames": frames, "fps": fps,
                                           "seconds": round((last - first) / fps, 3)}), encoding="utf-8")
