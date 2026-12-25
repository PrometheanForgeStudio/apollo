"""Lower levels of detail of a processed mesh. Run by Blender: blender -b --factory-startup --python this -- '<json>'

Args (JSON): input, outputs (list of GLB paths, one per level), ratios (list, the share of the
input's triangles each level keeps), report.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

import bpy  # noqa: E402

import common  # noqa: E402

a = common.args()
levels = []
for output, ratio in zip(a["outputs"], a["ratios"]):
    common.empty_scene()
    bpy.ops.import_scene.gltf(filepath=a["input"])
    common.drop_bone_shapes()
    objs = common.mesh_objects()
    if not objs:
        raise SystemExit("the GLB has no mesh")
    before = common.triangles(objs)
    for o in objs:
        mod = o.modifiers.new("lod", "DECIMATE")
        mod.ratio = ratio
        common.select_only([o])
        bpy.ops.object.modifier_apply(modifier=mod.name)
        o.data.validate()
    common.export_glb(output)
    levels.append({"file": os.path.basename(output), "ratio": ratio, "from": before,
                   "triangles": common.triangles(objs)})
common.write_report(a["report"], {"blender": bpy.app.version_string, "levels": levels})
