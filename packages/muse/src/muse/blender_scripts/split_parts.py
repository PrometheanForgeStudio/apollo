"""Cut a model into the parts each face was given. Run by Blender.

Args (JSON): input (GLB), labels (an .npy, one number per face), output (GLB), report.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

import bmesh  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402

import common  # noqa: E402
import parts_common  # noqa: E402

a = common.args()
whole = parts_common.load(a["input"])
labels = np.load(a["labels"])
if len(labels) != len(whole.data.polygons):
    sys.exit("split_parts: the parts do not fit this model")
made = []
whole.name = whole.data.name = "whole"  # so that part_1 is free, whatever it was called
lo, hi = common.bounds([whole])
size = [max(hi[i] - lo[i], 1e-9) for i in range(3)]
for number, label in enumerate(sorted(set(labels.tolist())), 1):
    part = whole.copy()
    part.data = whole.data.copy()
    bpy.context.scene.collection.objects.link(part)
    bm = bmesh.new()
    bm.from_mesh(part.data)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if labels[f.index] != label], context="FACES")
    bm.to_mesh(part.data)
    bm.free()
    part.name = part.data.name = f"part_{number}"
    low, high = common.bounds([part])
    x, y, z = ((low[i] + high[i]) / 2 for i in range(3))
    # the middle of the part in the model's box, as an engine shows it: right, up, front
    at = [round((x - lo.x) / size[0], 2), round((z - lo.z) / size[2], 2), round((hi.y - y) / size[1], 2)]
    made.append({"name": part.name, "faces": len(part.data.polygons), "at": at})
bpy.data.objects.remove(whole, do_unlink=True)
bpy.ops.export_scene.gltf(filepath=a["output"], export_format="GLB", export_yup=True)
common.write_report(a["report"], {"blender": bpy.app.version_string, "parts": made})
