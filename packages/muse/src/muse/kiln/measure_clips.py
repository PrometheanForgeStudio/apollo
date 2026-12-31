"""Apollo's: motion_measure.py on every clip of one GLB. `-- MODEL.glb OUT.json`.

A clip it cannot measure (a rig without kiln's humanoid bone names) is reported with the reason.
A model with no skeleton (a door, a swinging sign) gets what can be said of any moving parts: how
far they travel, how low they go and whether the loop closes.
"""
import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motion_measure as measures  # noqa: E402

model, out = sys.argv[sys.argv.index("--") + 1:][:2]
raw = Path(model).read_bytes()
length, = struct.unpack_from("<I", raw, 12)
names = [a.get("name") for a in json.loads(raw[20:20 + length]).get("animations", [])]
if not names:
    sys.exit("motion: this model has no animation clips")


def rigid(path):
    """Every clip of a model without a skeleton, from where its vertices are at each frame."""
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    scene = bpy.context.scene
    if any(o.type == "ARMATURE" for o in scene.objects):
        return None
    meshes = [o for o in scene.objects if o.type == "MESH"]
    moved = [d for o in scene.objects if (d := o.animation_data)]
    fps = scene.render.fps / scene.render.fps_base

    def points():
        deps = bpy.context.evaluated_depsgraph_get()
        found = []
        for o in meshes:
            ev = o.evaluated_get(deps)
            mesh = ev.to_mesh()
            found += [ev.matrix_world @ v.co for v in mesh.vertices]
            ev.to_mesh_clear()
        return found

    out = {}
    for name in names:
        strips = []
        for d in moved:
            d.action = None
            for track in d.nla_tracks:
                track.mute = track.name != name
                if not track.mute:
                    strips += list(track.strips)
        if not strips:
            out[name] = {"error": "could not measure: the clip moves nothing"}
            continue
        first, last = round(min(s.frame_start for s in strips)), round(max(s.frame_end for s in strips))
        scene.frame_set(first)
        start = points()
        travel, lowest, end = 0.0, min(p.z for p in start), start
        for frame in range(first + 1, last + 1):
            scene.frame_set(frame)
            end = points()
            travel = max(travel, max((a - b).length for a, b in zip(end, start)))
            lowest = min(lowest, min(p.z for p in end))
        out[name] = {"kind": "moving parts", "seconds": round((last - first) / fps, 3),
                     "furthest_travel_m": round(travel, 4), "lowest_m": round(lowest, 4),
                     "loop_seam_m": round(max((a - b).length for a, b in zip(end, start)), 4)}
    return out


report = rigid(model) or {}
for name in [] if report else names:
    try:
        report[name] = measures.measure(model, name=name)
    except Exception as e:  # noqa: BLE001 - one odd clip must not hide the others
        report[name] = {"error": f"could not measure: {type(e).__name__}: {e}"}
    print("motion:", name, "measured" if "error" not in report[name] else report[name]["error"])
Path(out).write_text(json.dumps(report, indent=1), encoding="utf-8")
