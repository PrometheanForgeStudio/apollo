"""What is in a model, read only: objects, materials, textures, mesh faults, bones, pose and clips.

    blender -b --factory-startup --python-exit-code 1 --python inspect_model.py -- model out.json
"""

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

model, out = sys.argv[-2:]
bpy.ops.wm.read_factory_settings(use_empty=True)
suffix = Path(model).suffix.lower()
if suffix == ".blend":
    bpy.ops.wm.open_mainfile(filepath=model, load_ui=False, use_scripts=False)
elif suffix == ".fbx":
    bpy.ops.import_scene.fbx(filepath=model)
elif suffix == ".obj":
    bpy.ops.wm.obj_import(filepath=model)
elif suffix == ".stl":
    bpy.ops.wm.stl_import(filepath=model, global_scale=0.001)
else:
    bpy.ops.import_scene.gltf(filepath=model)
scene = bpy.context.scene
armatures = [o for o in scene.objects if o.type == "ARMATURE"]
shapes = {pb.custom_shape for a in armatures for pb in a.pose.bones if pb.custom_shape}
meshes = [o for o in scene.objects if o.type == "MESH" and o not in shapes]
for a in armatures:
    a.data.pose_position = "REST"
bpy.context.view_layer.update()


def islands(bm):
    seen, count = set(), 0
    for v in bm.verts:
        if v in seen:
            continue
        count += 1
        stack = [v]
        seen.add(v)
        while stack:
            for e in stack.pop().link_edges:
                for other in e.verts:
                    if other not in seen:
                        seen.add(other)
                        stack.append(other)
    return count


def measure(obj):
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    edges = {
        "open": sum(1 for e in bm.edges if e.is_boundary),
        "shared_by_3_or_more": sum(1 for e in bm.edges if len(e.link_faces) > 2),
        "loose": sum(1 for e in bm.edges if not e.link_faces),
    }
    loose = sum(1 for v in bm.verts if not v.link_edges)
    # A glTF splits vertices at every UV and normal seam: weld a copy to count the real pieces.
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    welded_open = sum(1 for e in bm.edges if e.is_boundary)
    parts = islands(bm)
    bm.free()
    points = [obj.matrix_world @ v.co for v in mesh.vertices]
    size = [round(max(p[i] for p in points) - min(p[i] for p in points), 4) for i in range(3)] if points else [0, 0, 0]
    faces = [len(p.vertices) for p in mesh.polygons]
    return {
        "name": obj.name, "size_m": size, "lowest_m": round(min((p.z for p in points), default=0), 4),
        "vertices": len(mesh.vertices), "triangles": sum(n - 2 for n in faces),
        "quads": sum(n == 4 for n in faces), "ngons": sum(n > 4 for n in faces),
        "edges": edges, "open_after_weld": welded_open, "loose_vertices": loose, "separate_pieces": parts,
        "uv_layers": [layer.name for layer in mesh.uv_layers],
        "materials": [s.material.name if s.material else None for s in obj.material_slots],
        "vertex_groups": len(obj.vertex_groups),
        "shape_keys": [k.name for k in mesh.shape_keys.key_blocks][1:] if mesh.shape_keys else [],
    }


def material(mat):
    nodes = mat.node_tree.nodes if mat.node_tree else []
    bsdf = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
    out = {"name": mat.name, "textures": [
        {"name": n.image.name, "size": list(n.image.size)} for n in nodes if n.type == "TEX_IMAGE" and n.image]}
    if bsdf:
        for key, label in (("Base Color", "colour"), ("Roughness", "roughness"), ("Metallic", "metallic")):
            socket = bsdf.inputs[key]
            if socket.is_linked:
                out[label] = "from a node"
            elif key == "Base Color":
                out[label] = [round(v, 3) for v in socket.default_value][:3]
            else:
                out[label] = round(socket.default_value, 3)
    return out


def skeleton(arm):
    bones = arm.data.bones
    weighted = {}
    for o in meshes:
        names = {g.index: g.name for g in o.vertex_groups}
        for v in o.data.vertices:
            for g in v.groups:
                if g.weight > 0.01 and g.group in names:
                    weighted[names[g.group]] = weighted.get(names[g.group], 0) + 1
    deform = [b for b in bones if b.use_deform]
    arms = {}
    for bone in bones:
        low = bone.name.lower().replace("_", "").replace(".", "")
        if "upperarm" in low or low.endswith(("leftarm", "rightarm")):
            way = (arm.matrix_world.to_3x3() @ (bone.tail_local - bone.head_local)).normalized()
            arms[bone.name] = round(math.degrees(math.asin(max(-1, min(1, way.z)))), 1)
    return {
        "name": arm.name,
        "bones": [{"name": b.name, "parent": b.parent.name if b.parent else None,
                   "vertices": weighted.get(b.name, 0)} for b in bones],
        "deform_bones": len(deform),
        "bones_that_move_nothing": [b.name for b in deform if not weighted.get(b.name)],
        "upper_arm_degrees_from_level": arms,
    }


report = {
    "objects": [measure(o) for o in meshes],
    "materials": [material(m) for m in bpy.data.materials if m.users],
    "armatures": [skeleton(a) for a in armatures],
    "clips": [{"name": a.name, "frames": [round(v) for v in a.frame_range]} for a in bpy.data.actions],
    "fps": scene.render.fps / scene.render.fps_base,
}
report["total"] = {
    "triangles": sum(o["triangles"] for o in report["objects"]),
    "vertices": sum(o["vertices"] for o in report["objects"]),
}
points = [o.matrix_world @ v.co for o in meshes for v in o.data.vertices]
if points:
    report["total"]["size_m"] = [round(max(p[i] for p in points) - min(p[i] for p in points), 4) for i in range(3)]
    report["total"]["lowest_m"] = round(min(p.z for p in points), 4)
Path(out).write_text(json.dumps(report, indent=1), encoding="utf-8")
