"""Helpers shared by the scripts Blender runs. Imported inside Blender (bpy available), never by the core."""

import json
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector


def args() -> dict:
    argv = sys.argv
    return json.loads(argv[argv.index("--") + 1]) if "--" in argv else {}


def empty_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def drop_bone_shapes() -> int:
    """Delete the display shapes Blender's glTF importer makes for bones (an 'Icosphere' mesh):
    they are not part of the model, and would otherwise be measured and exported."""
    shapes = {pb.custom_shape for o in bpy.context.scene.objects if o.type == "ARMATURE"
              for pb in o.pose.bones if pb.custom_shape}
    for o in shapes:
        bpy.data.objects.remove(o, do_unlink=True)
    return len(shapes)


def mesh_objects():
    return [o for o in bpy.context.scene.objects if o.type == "MESH"]


def triangles(objs) -> int:
    total = 0
    for o in objs:
        for p in o.data.polygons:
            total += len(p.vertices) - 2
    return total


def non_manifold_edges(objs) -> int:
    total = 0
    for o in objs:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        total += sum(1 for e in bm.edges if not e.is_manifold and not e.is_boundary) + \
            sum(1 for e in bm.edges if e.is_boundary)
        bm.free()
    return total


def select_only(objs, active=None) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = active or (objs[0] if objs else None)


def join(objs):
    if len(objs) <= 1:
        return objs[0] if objs else None
    select_only(objs)
    bpy.ops.object.join()
    return bpy.context.view_layer.objects.active


def apply_transforms(objs) -> None:
    """Bake every transform, the parents' too, into the mesh data, and drop the empty nodes."""
    bpy.context.view_layer.update()
    for o in objs:
        world = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = world
    for o in [o for o in bpy.context.scene.objects if o.type == "EMPTY"]:
        bpy.data.objects.remove(o, do_unlink=True)
    for o in objs:
        if o.data.users > 1:  # instances share a mesh: each needs its own to bake into
            o.data = o.data.copy()
    select_only(objs)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)


def ensure_uvs(obj) -> bool:
    """Smart-project UVs if the mesh has none. Returns True when it made them.

    Joining parts with and without UVs leaves a layer of zeros, which counts as none."""
    layer = obj.data.uv_layers.active
    if layer and any(tuple(loop.uv) != (0.0, 0.0) for loop in layer.data):
        return False
    select_only([obj])
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.02)
    bpy.ops.object.mode_set(mode="OBJECT")
    return True


def bounds(objs):
    lo = Vector((1e30, 1e30, 1e30))
    hi = Vector((-1e30, -1e30, -1e30))
    for o in objs:
        for vertex in o.data.vertices:    # bound_box is larger than a turned object
            w = o.matrix_world @ vertex.co
            lo = Vector(map(min, lo, w))
            hi = Vector(map(max, hi, w))
    return lo, hi


def origin_to_base(obj) -> None:
    """Put the origin at the bottom centre of the mesh, and the object at the world origin."""
    lo, hi = bounds([obj])
    offset = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    obj.data.transform(Matrix.Translation(-offset))
    obj.matrix_world = Matrix.Identity(4)


def material(name, color, roughness=0.6, metallic=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    return mat


LIVE = None
"""Where `live()` writes; set by the script that runs an agent's change."""


def live() -> None:
    """Show the scene as it is now on the asset's page. Call it after a step worth watching."""
    if LIVE:
        partial = LIVE.with_name("live.part.glb")
        bpy.ops.export_scene.gltf(filepath=str(partial), export_format="GLB", export_yup=True)
        partial.replace(LIVE)    # the page never reads half a file


def export_glb(path, texture_format: str = "keep") -> None:
    options = {"export_image_format": "WEBP", "export_image_quality": 85} if texture_format == "webp" else {}
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", export_apply=True, export_yup=True, **options)


def write_report(path, data) -> None:
    with open(path, "w") as f:
        json.dump(data, f, indent=2)
    print("APOLLO_REPORT " + json.dumps(data))
