"""Clean a static mesh for a game engine. Run by Blender: blender -b --factory-startup --python this -- '<json>'

Args (JSON): input, output, report, max_triangles (int|null), target_height_m (float|null),
merge_distance (float, default 1e-5 of the size),
cleanup (auto|rebuild|quads|decimate), max_texture_px (int, baked textures), upright (bool), square_up (bool), join (bool, default true), make_uvs (bool, default true).

A heavy mesh with broken topology is rebuilt and re-textured instead of decimated (rebuild.py).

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
import rebuild  # noqa: E402
import upright  # noqa: E402

a = common.args()
common.empty_scene()
bpy.ops.import_scene.gltf(filepath=a["input"])
dropped = common.drop_bone_shapes()
objs = common.mesh_objects()
if not objs:
    raise SystemExit("the GLB has no mesh")
skinned = any(o.type == "ARMATURE" for o in bpy.context.scene.objects)
actions = [f"removed {dropped} bone display shape(s) the glTF importer adds"] if dropped else []
moves: list = []   # every move of the whole model, in order, so the source cameras can be found again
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
        moves.append(Matrix.Scale(s, 4))
        bpy.context.view_layer.update()
        actions.append(f"scaled height {hi.z - lo.z:.4f} m -> {target:.4f} m (x{s:.4f}) through the root objects")
    lo, hi = common.bounds(objs)
    offset = Matrix.Translation((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z))
    for o in roots:
        o.matrix_world = offset @ o.matrix_world
    moves.append(offset)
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
    if a.get("upright"):
        turned = upright.stand_up(objs, moves)
        if turned:
            actions.append(f"stood upright: tilted {turned:.1f} degrees")
    if a.get("square_up"):
        yaw = upright.square_up(objs, moves)
        if yaw is not None:
            actions.append(f"squared up: turned {yaw:+.1f} degrees to face front")
    budget = a.get("max_triangles")
    tris = common.triangles(objs)
    cleanup = a.get("cleanup") or "auto"
    asked = cleanup in ("rebuild", "quads")
    if budget and len(objs) == 1 and (asked or cleanup == "auto" and rebuild.needed(objs[0], tris, budget)):
        rebuilt = rebuild.rebuild(objs[0], budget, int(a.get("max_texture_px") or 2048), quads=cleanup == "quads")
        if rebuilt:
            objs = [rebuilt]
            shape = "quads" if rebuilt.get("apollo_quads") else "triangles"
            actions.append(f"rebuilt {'the' if asked else 'a heavy, non-manifold'} mesh: {tris} -> "
                           f"{common.triangles(objs)} triangles (voxel remesh, {shape}, new UVs, textures "
                           "baked from the original)")
            if cleanup == "quads" and shape != "quads":
                actions.append("QuadriFlow declined this mesh: it was reduced as triangles instead")
            tris = common.triangles(objs)
        elif asked:
            actions.append("not rebuilt (open sheets, several materials that cannot be baked, or glowing or "
                           "transparent ones): reduced by decimation instead")
    if budget and tris > budget:
        start = tris
        for attempt in range(3):
            for o in objs:
                if attempt:
                    # Collapse can't pass edges shared by three or more faces (common in AI meshes): split them.
                    bm = bmesh.new()
                    bm.from_mesh(o.data)
                    bmesh.ops.split_edges(bm, edges=[e for e in bm.edges if len(e.link_faces) > 2])
                    bm.to_mesh(o.data)
                    bm.free()
                mod = o.modifiers.new("decimate", "DECIMATE")
                mod.ratio = max(min(budget / common.triangles(objs), 1.0), 0.01)
                common.select_only([o])
                bpy.ops.object.modifier_apply(modifier=mod.name)
            tris = common.triangles(objs)
            if tris <= budget:
                break
        actions.append(f"decimated {start} -> {tris} triangles (budget {budget})")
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
            moves.append(Matrix.Scale(s, 4))
            actions.append(f"scaled height {height:.4f} m -> {target:.4f} m (x{s:.4f})")
    for o in objs:
        o.data.validate()  # reducing a broken mesh can leave invalid faces behind
        o.data.update()
    bpy.context.view_layer.update()  # or the bounds used below are those from before the scaling
    at = common.bounds(objs)[0]
    for o in objs:
        common.origin_to_base(o)
    bpy.context.view_layer.update()
    moves.append(Matrix.Translation(common.bounds(objs)[0] - at))
    actions.append("origin at bottom centre, object at world origin")

lo, hi = common.bounds(objs)
after = {"triangles": common.triangles(objs), "objects": len(objs),
         "open_or_non_manifold_edges": common.non_manifold_edges(objs),
         "size_m": [round(v, 5) for v in (hi - lo)]}
placement = Matrix.Identity(4)
for move in moves:
    placement = move @ placement
common.export_glb(a["output"], a.get("texture_format") or "keep")
common.write_report(a["report"], {"blender": bpy.app.version_string, "skinned": skinned,
                                  "before": before, "after": after, "actions": actions,
                                  "placement": [list(row) for row in placement]})
