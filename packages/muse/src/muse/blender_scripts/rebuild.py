"""Rebuild a heavy, broken mesh instead of decimating it. Imported by process_mesh.py.

Image-to-3D output is often not one surface: hundreds of thousands of triangles with edges shared
by three or more faces. Collapsing that to a game budget crumples it. So: wrap one closed skin
around it (voxel remesh), reduce the skin, unwrap it, and bake the original's colour,
roughness, metalness and surface detail onto the new textures.
"""

import bmesh
import bpy

import common

HEAVY = 4            # rebuild only when the budget is under 1/4 of what the mesh has
BROKEN = 0.0005      # ... and more than this share of its edges joins three or more faces
VOXELS = 400         # across the model's diagonal; coarser punches holes through thin walls
BOUNDS_DRIFT = 0.03  # a rebuild whose size moved by more than this share has lost part of the model


def needed(obj, triangles: int, budget: int) -> bool:
    if triangles <= budget * HEAVY:
        return False
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    share = sum(1 for e in bm.edges if len(e.link_faces) > 2) / max(len(bm.edges), 1)
    bm.free()
    return share > BROKEN


def _principled(mat):
    if not mat or not mat.use_nodes:
        return None
    return next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)


def _bakeable(obj) -> bool:
    """Opaque, non-glowing Principled materials: what the bake below can carry over."""
    mats = list(obj.data.materials)
    for mat in mats:
        bsdf = _principled(mat)
        if not bsdf or bsdf.inputs["Alpha"].is_linked or bsdf.inputs["Alpha"].default_value < 1:
            return False
        glow = bsdf.inputs["Emission Color"]
        if bsdf.inputs["Emission Strength"].default_value and (glow.is_linked or any(glow.default_value[:3])):
            return False
    return bool(mats)


def _emit(source, channels: str) -> None:
    """Make every source material glow with the value to copy, so an EMIT bake reads it exactly."""
    for mat in source.data.materials:
        tree, bsdf = mat.node_tree, _principled(mat)
        output = next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output)
        emission = tree.nodes.new("ShaderNodeEmission")

        def feed(socket, name):
            wanted = bsdf.inputs[name]
            if wanted.is_linked:
                tree.links.new(wanted.links[0].from_socket, socket)
            else:
                value = wanted.default_value
                socket.default_value = list(value) if hasattr(value, "__len__") else value

        if channels == "colour":
            feed(emission.inputs["Color"], "Base Color")
        else:  # the glTF packing: green = roughness, blue = metalness
            combine = tree.nodes.new("ShaderNodeCombineColor")
            combine.inputs[0].default_value = 1.0
            feed(combine.inputs[1], "Roughness")
            feed(combine.inputs[2], "Metallic")
            tree.links.new(combine.outputs[0], emission.inputs["Color"])
        tree.links.new(emission.outputs[0], output.inputs["Surface"])


def _bake(source, target, size: int, diagonal: float) -> None:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"  # the one device every machine has
    scene.cycles.samples = 1
    material = bpy.data.materials.new("baked")
    material.use_nodes = True
    tree, bsdf = material.node_tree, _principled(material)
    target.data.materials.clear()
    target.data.materials.append(material)

    def texture(name, data):
        image = bpy.data.images.new(name, size, size, alpha=False)
        if data:
            image.colorspace_settings.name = "Non-Color"
        node = tree.nodes.new("ShaderNodeTexImage")
        node.image = image
        return node

    colour, orm, normal = texture("basecolor", False), texture("orm", True), texture("normal", True)
    common.select_only([source, target], active=target)

    def bake(node, kind):
        tree.nodes.active = node
        bpy.ops.object.bake(type=kind, use_selected_to_active=True, cage_extrusion=diagonal * 0.01,
                            max_ray_distance=diagonal * 0.04, margin=8, use_clear=True)
        node.image.pack()

    bake(normal, "NORMAL")  # first: _emit replaces the source's surface shader
    _emit(source, "colour")
    bake(colour, "EMIT")
    _emit(source, "orm")
    bake(orm, "EMIT")

    tree.links.new(colour.outputs["Color"], bsdf.inputs["Base Color"])
    split = tree.nodes.new("ShaderNodeSeparateColor")
    tree.links.new(orm.outputs["Color"], split.inputs[0])
    tree.links.new(split.outputs[1], bsdf.inputs["Roughness"])
    tree.links.new(split.outputs[2], bsdf.inputs["Metallic"])
    normal_map = tree.nodes.new("ShaderNodeNormalMap")
    tree.links.new(normal.outputs["Color"], normal_map.inputs["Color"])
    tree.links.new(normal_map.outputs[0], bsdf.inputs["Normal"])


def _quads(target, budget: int) -> bool:
    """QuadriFlow the closed skin into about `budget` triangles' worth of quads. It declines with a
    warning, not an error, when it cannot: then the mesh is left as it was, and False says so."""
    common.select_only([target])
    # It refuses the voxel skin as it comes ("needs to be manifold"), and takes it once collapsed.
    before = common.triangles([target])
    if before > budget * 10:
        mod = target.modifiers.new("before-quads", "DECIMATE")
        mod.ratio = budget * 10 / before
        bpy.ops.object.modifier_apply(modifier=mod.name)
        before = common.triangles([target])
    try:
        bpy.ops.object.quadriflow_remesh(mode="FACES", target_faces=max(budget // 2, 4))
    except RuntimeError:
        return False
    after = common.triangles([target])
    return after != before and after <= budget * 3


def _tidy(mesh) -> None:
    """Drop what the collapse leaves of a tiny loose piece: it folds it flat into two faces on the
    same corners, and validating removes one, leaving the other with every edge open."""
    if not mesh.validate():
        return
    bm = bmesh.new()
    bm.from_mesh(mesh)
    lone = [f for f in bm.faces if all(e.is_boundary for e in f.edges)]
    bmesh.ops.delete(bm, geom=lone, context="FACES")
    bm.to_mesh(mesh)
    bm.free()


def rebuild(obj, budget: int, max_texture_px: int, quads: bool = False, minimum_px: int = 256):
    """A new object standing in for `obj` (which is removed), or None to leave `obj` to decimation.
    `quads` asks for quad topology (QuadriFlow), and falls back to triangles when it declines."""
    if not _bakeable(obj):
        return None
    diagonal = obj.dimensions.length
    target = obj.copy()
    target.data = obj.data.copy()
    target.data.materials.clear()
    bpy.context.scene.collection.objects.link(target)
    common.select_only([target])
    target.data.remesh_voxel_size = diagonal / VOXELS
    bpy.ops.object.voxel_remesh()
    if quads and _quads(target, budget):
        target["apollo_quads"] = True
    skin = common.triangles([target])
    # QuadriFlow only approximates its target; a small overshoot is brought back inside the budget.
    if skin > budget:
        mod = target.modifiers.new("decimate", "DECIMATE")
        mod.ratio = budget / skin
        bpy.ops.object.modifier_apply(modifier=mod.name)
    _tidy(target.data)
    bpy.context.view_layer.update()
    drift = max(abs(a - b) for a, b in zip(obj.dimensions, target.dimensions)) / diagonal
    if common.triangles([target]) < budget / 4 or drift > BOUNDS_DRIFT:
        # Open sheets (leaves, cloth) have no inside to wrap.
        bpy.data.objects.remove(target, do_unlink=True)
        return None
    while target.data.uv_layers:
        target.data.uv_layers.remove(target.data.uv_layers[0])
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.003)
    bpy.ops.object.mode_set(mode="OBJECT")
    target.data.shade_smooth()
    size = 1 << (max(min(max_texture_px, 2048), minimum_px).bit_length() - 1)
    _bake(obj, target, size, diagonal)
    name = obj.name
    bpy.data.objects.remove(obj, do_unlink=True)
    target.name = name
    return target
