"""Clean a static mesh for a game engine. Run by Blender: blender -b --factory-startup --python this -- '<json>'

Args (JSON): input, output, report, max_triangles (int|null), target_height_m (float|null),
merge_distance (float, default 1e-5 of the size), join (bool, default true), make_uvs (bool, default true).

Skinned meshes (an armature present) are left geometrically untouched: joining, merging and
decimation would break skin weights, so only the report and export happen.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Matrix  # noqa: E402

import common  # noqa: E402

a = common.args()
common.empty_scene()
bpy.ops.import_scene.gltf(filepath=a["input"])
dropped = common.drop_bone_shapes()
objs = common.mesh_objects()
if not objs:
    raise SystemExit("the GLB has no mesh")
skinned = any(o.type == "ARMATURE" for o in bpy.context.scene.objects)
actions = [f"removed {dropped} bone display shape(s) the glTF importer adds"] if dropped else []
before = {"triangles": common.triangles(objs), "objects": len(objs), "open_or_non_manifold_edges": common.non_manifold_edges(objs)}

if skinned:
    actions.append("skinned mesh: geometry left untouched (join, merge and decimate would break skin weights)")
    # Scale and place through the root objects only: mesh data and weights stay as they are.
    roots = [o for o in bpy.context.scene.objects if o.parent is None]
    target = a.get("target_height_m")
    lo, hi = common.bounds(objs)
    if target and hi.z - lo.z > 1e-9:
        s = target / (hi.z - lo.z)
        for o in roots:
            o.matrix_world = Matrix.Scale(s, 4) @ o.matrix_world
        bpy.context.view_layer.update()
        actions.append(f"scaled height {hi.z - lo.z:.4f} m -> {target:.4f} m (x{s:.4f}) through the root objects")
    lo, hi = common.bounds(objs)
    offset = Matrix.Translation((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z))
    for o in roots:
        o.matrix_world = offset @ o.matrix_world
    bpy.context.view_layer.update()
    actions.append("moved the root objects so the model stands at the origin")
else:
    common.apply_transforms(objs)
    actions.append("applied object transforms")
    if a.get("join", True) and len(objs) > 1:
        obj = common.join(objs)
        objs = [obj]
        actions.append(f"joined {before['objects']} objects into one")
    lo, hi = common.bounds(objs)
    size = max((hi - lo).length, 1e-6)
    merge = a.get("merge_distance") or size * 1e-5
    for o in objs:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        n0 = len(bm.verts)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=merge)
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=merge)
        loose = [v for v in bm.verts if not v.link_faces]
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        merged = n0 - len(bm.verts)
        bm.to_mesh(o.data)
        bm.free()
        o.data.update()
        actions.append(f"{o.name}: merged/removed {merged} vertices (distance {merge:.2e}), made face normals consistent")
    budget = a.get("max_triangles")
    tris = common.triangles(objs)
    if budget and tris > budget:
        for o in objs:
            mod = o.modifiers.new("decimate", "DECIMATE")
            mod.ratio = max(budget / tris, 0.01)
            common.select_only([o])
            bpy.ops.object.modifier_apply(modifier=mod.name)
        actions.append(f"decimated {tris} -> {common.triangles(objs)} triangles (budget {budget})")
    if a.get("make_uvs", True):
        for o in objs:
            if common.ensure_uvs(o):
                actions.append(f"{o.name}: had no UVs, made them with Smart UV Project")
    target = a.get("target_height_m")
    if target:
        lo, hi = common.bounds(objs)
        height = hi.z - lo.z
        if height > 1e-9:
            s = target / height
            for o in objs:
                o.data.transform(Matrix.Scale(s, 4))
            actions.append(f"scaled height {height:.4f} m -> {target:.4f} m (x{s:.4f})")
    for o in objs:
        common.origin_to_base(o)
    actions.append("origin at bottom centre, object at world origin")

lo, hi = common.bounds(objs)
after = {"triangles": common.triangles(objs), "objects": len(objs),
         "open_or_non_manifold_edges": common.non_manifold_edges(objs),
         "size_m": [round(v, 5) for v in (hi - lo)]}
common.export_glb(a["output"])
common.write_report(a["report"], {"blender": bpy.app.version_string, "skinned": skinned,
                                  "before": before, "after": after, "actions": actions})
