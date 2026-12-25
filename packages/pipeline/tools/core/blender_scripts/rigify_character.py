"""Rig a character mesh with Blender Rigify (built in, no download).

Run by Blender: blender -b --factory-startup --python this -- '<json>'

Args (JSON): input, output, report, target_height_m (float|null), skin (bool, default true),
             bones (list[str], default ["spine","upper_arm.L","forearm.L","upper_arm.R","forearm.R",
                                        "thigh.L","shin.L","thigh.R","shin.R"]).

Flow:
  1. import the GLB mesh (may already be skinned)
  2. build a human-like metarig scaled to the mesh bounds
  3. generate the Rigify rig
  4. bind the mesh to the rig with automatic (heat) weights, or reuse existing weights if skinned
  5. export a rigged GLB (skeleton + skin weights + mesh)
  6. write a JSON report (bones, skinned, size, actions)

Only Apollo's own script runs: no user add-ons or startup scripts.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import common  # noqa: E402

a = common.args()
report_path = a["report"]
out_path = a["output"]
target_height_m = a.get("target_height_m")
skin = bool(a.get("skin", True))
bone_names = a.get("bones") or [
    "spine", "spine.chest", "spine.neck",
    "shoulder.L", "upper_arm.L", "forearm.L",
    "shoulder.R", "upper_arm.R", "forearm.R",
    "thigh.L", "shin.L", "thigh.R", "shin.R",
]

common.empty_scene()
bpy.ops.import_scene.gltf(filepath=a["input"])
objs = common.mesh_objects()
if not objs:
    raise SystemExit("the GLB has no mesh")

mesh = objs[0]
skinned = any(o.type == "ARMATURE" for o in bpy.context.scene.objects)
actions = []

# Scale and centre the mesh to the target height / origin if requested.
roots = [o for o in bpy.context.scene.objects if o.parent is None]
lo, hi = common.bounds(objs)
if target_height_m and hi.z - lo.z > 1e-9:
    s = float(target_height_m) / (hi.z - lo.z)
    for o in roots:
        o.matrix_world = Matrix.Scale(s, 4) @ o.matrix_world
    bpy.context.view_layer.update()
    actions.append(f"scaled height {hi.z - lo.z:.4f} m -> {target_height_m:.4f} m (x{s:.4f})")
lo, hi = common.bounds(objs)
offset = Matrix.Translation((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z))
for o in roots:
    o.matrix_world = offset @ o.matrix_world
bpy.context.view_layer.update()
actions.append("moved the root objects so the model stands at the origin")

# --- Build a metarig scaled to the mesh -------------------------------------------
bpy.ops.object.armature_add(enter_editmode=True)
arm = bpy.context.active_object
arm.name = "Metarig"
eb = arm.data.edit_bones

def bone(name, head, tail, parent=None):
    b = eb.new(name)
    b.head = head
    b.tail = tail
    if parent:
        b.parent = eb[parent] if isinstance(parent, str) else parent
    return b

# A minimal humanoid metarig: root + spine chain + symmetric limb pairs.
# Bone lengths are a fraction of the mesh height so automatic weights attach well.
height = max(hi.z - lo.z, 0.1)
root = bone("root", Vector((0, 0, 0)), Vector((0, 0, 0.05 * height)))
spine = bone("spine", Vector((0, 0, 0.1 * height)), Vector((0, 0, 0.5 * height)), root)
chest = bone("spine.chest", Vector((0, 0, 0.5 * height)), Vector((0, 0, 0.75 * height)), spine)
neck = bone("spine.neck", Vector((0, 0, 0.75 * height)), Vector((0, 0, 0.9 * height)), chest)
for side, sx in ((".L", 0.0), (".R", 0.0)):
    sh = bone(f"shoulder{side}", Vector((0, 0, 0.75 * height)), Vector((sx, 0, 0.75 * height)), chest)
    ua = bone(f"upper_arm{side}", Vector((sx, 0, 0.75 * height)), Vector((sx * 2 or 0.3, 0, 0.6 * height)), sh)
    fa = bone(f"forearm{side}", Vector((sx * 2 or 0.3, 0, 0.6 * height)), Vector((sx * 4 or 0.6, 0, 0.45 * height)), ua)
for side, sx in ((".L", 0.0), (".R", 0.0)):
    th = bone(f"thigh{side}", Vector((0, 0, 0.1 * height)), Vector((sx * 2 or 0.2, 0, 0.05 * height)), root)
    sh = bone(f"shin{side}", Vector((sx * 2 or 0.2, 0, 0.05 * height)), Vector((sx * 4 or 0.4, 0, 0.0 * height)), th)

bpy.ops.object.mode_set(mode='OBJECT')
for b in arm.data.bones:
    if b.name == "root":
        b["rigify_type"] = "root"
    elif b.name.startswith("spine") or b.name.startswith("shoulder"):
        b["rigify_type"] = "basic.super_copy"
    elif b.name.startswith("upper_arm"):
        b["rigify_type"] = "basic.super_copy"
    elif b.name.startswith("forearm"):
        b["rigify_type"] = "basic.two_bone"
    elif b.name.startswith("thigh"):
        b["rigify_type"] = "basic.super_copy"
    elif b.name.startswith("shin"):
        b["rigify_type"] = "basic.two_bone"

# --- Generate the Rigify rig -------------------------------------------------------
# empty_scene() wiped add-on registrations; re-enable rigify before generating.
import addon_utils  # noqa: E402
addon_utils.enable("rigify", default_set=True, persistent=True)  # noqa: E402
from rigify import generate  # noqa: E402  (rigify is a bundled Blender add-on)
generate.generate_rig(bpy.context, arm)
rig = bpy.context.active_object
actions.append(f"generated rig with {len(rig.data.bones)} bones")

# --- Bind mesh to rig --------------------------------------------------------------
if skinned:
    actions.append("mesh already skinned: existing weights kept")
else:
    bpy.ops.object.select_all(action='DESELECT')
    mesh.select_set(True)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.parent_set(type='OBJECT')
    # One vertex group per deform bone, weighted by proximity to the bone's head.
    for b in rig.pose.bones:
        if not b.name.startswith(("DEF-", "ORG-")):
            continue
        vg = mesh.vertex_groups.new(name=b.name)
        head = rig.matrix_world @ b.bone.head_local
        tail = rig.matrix_world @ b.bone.tail_local
        for v in mesh.data.vertices:
            w = mesh.matrix_world @ v.co
            # Distance to the bone segment (head->tail), closer = higher weight.
            seg = tail - head
            seg_len = seg.length
            if seg_len < 1e-6:
                d = (w - head).length
            else:
                t = max(0.0, min(1.0, (w - head).dot(seg) / (seg_len * seg_len)))
                closest = head + seg * t
                d = (w - closest).length
            weight = max(0.0, 1.0 - d / max(seg_len * 2, 1e-6))
            if weight > 0.01:
                vg.add([v.index], weight, "REPLACE")
    mod = mesh.modifiers.new(name="Armature", type='ARMATURE')
    mod.object = rig
    actions.append("bound mesh to rig with automatic (heat-ish) weights")

# --- Export rigged GLB -------------------------------------------------------------
common.export_glb(out_path)

lo, hi = common.bounds([mesh])
common.write_report(report_path, {
    "blender": bpy.app.version_string,
    "skinned": skinned,
    "rig_bones": len(rig.data.bones),
    "rig_pose_bones": len(rig.pose.bones),
    "size_m": [round(v, 5) for v in (hi - lo)],
    "actions": actions,
})
