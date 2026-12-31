"""Run one approved change script on a model: import, run it, export.

The script is not Apollo's: a person read and approved it before this runs (ADR 0008). It gets an
open scene holding the model, with `bpy`, `bmesh`, `mathutils` and `common` already imported.
"""

import os
import sys
from pathlib import Path

import bmesh
import bpy
import mathutils

sys.path.insert(0, str(Path(__file__).parent))
import common  # noqa: E402

a = common.args()
common.LIVE = Path(a["output"]).with_name("live.glb")
common.empty_scene()
if a["input"]:
    bpy.ops.import_scene.gltf(filepath=a["input"])
    common.drop_bone_shapes()


def measure():
    meshes = common.mesh_objects()
    if not meshes:
        raise SystemExit("the model has no mesh left")
    bpy.context.view_layer.update()
    lo, hi = common.bounds(meshes)
    return {"triangles": common.triangles(meshes), "size_m": [round(v, 5) for v in (hi - lo)]}


before = measure() if a["input"] else None
source = Path(a["script"]).read_text(encoding="utf-8")
# The script is not handed the person's keys.
for name in [n for n in os.environ if n.endswith(("_API_KEY", "_TOKEN", "_SECRET"))]:
    del os.environ[name]
exec(compile(source, "change.py", "exec"),
     {"__name__": "__change__", "bpy": bpy, "bmesh": bmesh, "mathutils": mathutils, "common": common,
      "TEXTURES": a.get("textures") or {}})
if bpy.context.object and bpy.context.object.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")
after = measure()
# Applying modifiers would bake a rig's pose into the mesh.
rigged = any(o.type == "ARMATURE" for o in bpy.context.scene.objects)
bpy.ops.export_scene.gltf(filepath=a["output"], export_format="GLB", export_apply=not rigged, export_yup=True)
common.write_report(a["report"], {"blender": bpy.app.version_string, "before": before, "after": after})
