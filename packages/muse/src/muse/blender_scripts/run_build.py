"""Run one build script in a background Blender and keep what it made (tools/core/build_scripts.py).

The script is an agent's. It starts in the asset's work file, or in an empty scene that may hold one
version's model, with `bpy`, `bmesh`, `mathutils` and `common` importable, and `tools.core` too.
"""

import contextlib
import io
import os
import sys
from pathlib import Path

import bmesh
import bpy
import mathutils

sys.path.insert(0, str(Path(__file__).parent))
import common  # noqa: E402

a = common.args()
if a.get("tools"):       # where `tools` is; this file does not know where the app put it
    sys.path.append(a["tools"])
if a["source"]:
    bpy.ops.wm.open_mainfile(filepath=a["source"])
else:
    common.empty_scene()
    if a["model"]:
        bpy.ops.import_scene.gltf(filepath=a["model"])
        common.drop_bone_shapes()

# The script is not handed the person's keys.
for name in [n for n in os.environ if n.endswith(("_API_KEY", "_TOKEN", "_SECRET"))]:
    del os.environ[name]
printed = io.StringIO()
space = {"__name__": "__build__", "bpy": bpy, "bmesh": bmesh, "mathutils": mathutils, "common": common}
with contextlib.redirect_stdout(printed):
    exec(compile(Path(a["script"]).read_text(encoding="utf-8"), a["script"], "exec"), space)

if bpy.context.object and bpy.context.object.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")
bpy.context.view_layer.update()
meshes = common.mesh_objects()
scene = {"objects": [o.name for o in bpy.context.scene.objects][:200], "triangles": common.triangles(meshes)}
if meshes:
    lo, hi = common.bounds(meshes)
    scene["size_m"] = [round(v, 5) for v in (hi - lo)]
    rigged = any(o.type == "ARMATURE" for o in bpy.context.scene.objects)
    bpy.ops.export_scene.gltf(filepath=a["glb"], export_format="GLB", export_apply=not rigged,
                              export_yup=True, use_active_scene=True)
bpy.context.preferences.filepaths.save_version = 0      # no work.blend1 beside it
bpy.ops.wm.save_as_mainfile(filepath=a["blend"], compress=True)
result = space.get("result")
common.write_report(a["report"], {"result": result if isinstance(result, (dict, list, str, int, float, type(None))) else repr(result),
                                  "printed": printed.getvalue()[-12_000:], "scene": scene})
