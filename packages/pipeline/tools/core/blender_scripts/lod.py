"""Lower levels of detail of a processed mesh. Run by Blender: blender -b --factory-startup --python this -- '<json>'

Args (JSON): input, outputs (list of GLB paths, one per level), ratios (list, the share of the
input's triangles each level keeps), report, bake (bool: give each level its own textures, with
the relief it lost baked into a normal map), max_texture_px (the input's; halved for each level).

A level that cannot be baked (several objects, open sheets, glowing or transparent materials) is
decimated and keeps the input's textures.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

import bpy  # noqa: E402

import common  # noqa: E402
import rebuild  # noqa: E402

a = common.args()
levels = []
for level, (output, ratio) in enumerate(zip(a["outputs"], a["ratios"]), start=1):
    common.empty_scene()
    bpy.ops.import_scene.gltf(filepath=a["input"])
    common.drop_bone_shapes()
    objs = common.mesh_objects()
    if not objs:
        raise SystemExit("the GLB has no mesh")
    before = common.triangles(objs)
    baked = None
    if a.get("bake") and len(objs) == 1:
        size = int(a.get("max_texture_px") or 2048) >> level
        baked = rebuild.rebuild(objs[0], max(int(before * ratio), 4), size, minimum_px=128)
    if baked:
        objs = [baked]
    for o in [] if baked else objs:
        mod = o.modifiers.new("lod", "DECIMATE")
        mod.ratio = ratio
        common.select_only([o])
        bpy.ops.object.modifier_apply(modifier=mod.name)
        o.data.validate()
    common.export_glb(output)
    levels.append({"file": os.path.basename(output), "ratio": ratio, "from": before,
                   "triangles": common.triangles(objs), "baked": bool(baked)})
common.write_report(a["report"], {"blender": bpy.app.version_string, "levels": levels})
