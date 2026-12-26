"""Run one approved change script on a model: import, run it, export.

The script is not Apollo's: a person read and approved it before this runs (ADR 0008). It gets an
open scene holding the model, with `bpy`, `bmesh`, `mathutils` and `common` already imported.
"""

import sys
from pathlib import Path

import bmesh
import bpy
import mathutils

sys.path.insert(0, str(Path(__file__).parent))
import common  # noqa: E402

a = common.args()
common.empty_scene()
bpy.ops.import_scene.gltf(filepath=a["input"])
common.drop_bone_shapes()


def measure():
    meshes = common.mesh_objects()
    if not meshes:
        raise SystemExit("the model has no mesh left")
    bpy.context.view_layer.update()
    lo, hi = common.bounds(meshes)
    return {"triangles": common.triangles(meshes), "size_m": [round(v, 5) for v in (hi - lo)]}


before = measure()
source = Path(a["script"]).read_text(encoding="utf-8")
exec(compile(source, "change.py", "exec"),
     {"__name__": "__change__", "bpy": bpy, "bmesh": bmesh, "mathutils": mathutils, "common": common})
if bpy.context.object and bpy.context.object.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")
after = measure()
common.export_glb(a["output"])
common.write_report(a["report"], {"blender": bpy.app.version_string, "before": before, "after": after})
