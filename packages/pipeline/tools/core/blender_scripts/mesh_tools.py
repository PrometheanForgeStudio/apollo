"""One mesh operation of a workflow node. Run by Blender:

    blender -b --factory-startup --python-exit-code 1 --python mesh_tools.py -- '<json>'

Args (JSON): op, input, report, output (a GLB; for `extract` the folder for the maps) and the
operation's own. Axes are the ones glTF and game engines show: Y up, the front toward +Z.
Blender's are Z up with the front toward -Y; only this file has to know.
"""

import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

import bmesh  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

import common  # noqa: E402

MAPS = ("base_color", "roughness", "metallic", "normal", "ao")
# A glTF axis as a Blender direction.
TOWARD = {"+x": (1, 0, 0), "-x": (-1, 0, 0), "+y": (0, 0, 1), "-y": (0, 0, -1), "+z": (0, -1, 0), "-z": (0, 1, 0)}


def load(path):
    common.empty_scene()
    bpy.ops.import_scene.gltf(filepath=path)
    common.drop_bone_shapes()
    objs = common.mesh_objects()
    if not objs:
        raise SystemExit("the GLB has no mesh")
    skinned = any(o.type == "ARMATURE" for o in bpy.context.scene.objects)
    if not skinned:
        common.apply_transforms(objs)
    return objs, skinned


def move(objs, skinned, matrix):
    """The whole model by `matrix`: into the mesh data, or, when skinned, through the roots so
    that the weights stay as they are."""
    if skinned:
        for o in [o for o in bpy.context.scene.objects if o.parent is None]:
            o.matrix_world = matrix @ o.matrix_world
    else:
        for o in objs:
            o.data.transform(matrix)
            o.data.update()
    bpy.context.view_layer.update()


def size(objs):
    """Width, height, depth, as an engine shows them."""
    lo, hi = common.bounds(objs)
    d = hi - lo
    return [round(d.x, 5), round(d.z, 5), round(d.y, 5)]


def bounds(objs):
    """The lowest and highest corner, as an engine shows them."""
    lo, hi = common.bounds(objs)
    return ([round(v, 5) for v in (lo.x, lo.z, -hi.y)], [round(v, 5) for v in (hi.x, hi.z, -lo.y)])


def points(objs):
    return np.array([o.matrix_world @ v.co for o in objs for v in o.data.vertices])


def box_fractions(said):
    """{"x": …, "y": …, "z": …}, each from 0 to 1 across the model's box, out of a reply that holds it."""
    try:
        given = json.loads(said[said.index("{"):said.rindex("}") + 1])
        found = [float(given[axis]) for axis in ("x", "y", "z")]
    except (ValueError, KeyError, TypeError):
        raise SystemExit(f'the point is not {{"x": 0.5, "y": 0, "z": 0.5}}: {said[:200]}') from None
    if not all(0 <= value <= 1 for value in found):
        raise SystemExit(f"the point is outside the model's box (0 to 1 on each axis): {said[:200]}")
    return found


def origin(objs, skinned, a):
    """Move the model so the chosen point of it is at the origin: a point of its box, or axis by axis."""
    at = points(objs)
    lo, hi = at.min(axis=0), at.max(axis=0)
    centre = (lo + hi) / 2
    # The middle of what stands on the ground: the vertices in the lowest hundredth of the height.
    foot = at[at[:, 2] <= lo[2] + (hi[2] - lo[2]) * 0.01]
    foot = (foot.min(axis=0) + foot.max(axis=0)) / 2
    area, mass = 0.0, Vector((0, 0, 0))
    for o in objs:
        for p in o.data.polygons:
            mass += (o.matrix_world @ p.center) * p.area
            area += p.area
    mass = mass / area if area else Vector(centre)
    offset = [0.0, 0.0, 0.0]
    if said := (a.get("point") or "").strip():
        x, y, z = box_fractions(said)
        # As an engine shows it: x to the right, y up, z to the front (Blender's -Y).
        offset = [lo[0] + x * (hi[0] - lo[0]), hi[1] - z * (hi[1] - lo[1]), lo[2] + y * (hi[2] - lo[2])]
        move(objs, skinned, Matrix.Translation(-Vector(offset)))
        return [f"origin set to x={x}, y={y}, z={z} of the model's box"]
    # (setting, Blender axis, whether glTF's lower end is Blender's upper one)
    for name, axis, flipped in (("x", 0, False), ("y", 2, False), ("z", 1, True)):
        where = a[name]
        low, high = (hi, lo) if flipped else (lo, hi)
        offset[axis] = {"min": low[axis], "center": centre[axis], "max": high[axis], "mass": mass[axis],
                        "footprint": foot[axis]}[where]
    move(objs, skinned, Matrix.Translation(-Vector(offset)))
    return [f"origin set to x={a['x']}, y={a['y']}, z={a['z']}"]


def face(objs, skinned, a):
    """Turn the model so that its front, +Z, points along the chosen axis."""
    front, wanted = Vector(TOWARD["+z"]), Vector(TOWARD[a["axis"]])
    if front.angle(wanted) > math.pi - 1e-3:   # straight back: turn about the vertical, not end over end
        turn = Matrix.Rotation(math.pi, 4, "Z")
    else:
        turn = front.rotation_difference(wanted).to_matrix().to_4x4()
    move(objs, skinned, turn)
    return [f"turned the front toward {a['axis']}"]


def level(objs, skinned, a):
    import upright

    if skinned:
        raise SystemExit("a rigged model is not leveled: level it before rigging")
    turned = upright.stand_up(objs)
    return [f"stood upright: tilted {turned:.1f} degrees" if turned else "already upright: left as it was"]


def fit(objs, skinned, a):
    """Scale to a width, height and depth in metres; 0 leaves that one to the others."""
    now = size(objs)
    wanted = [a["width"], a["height"], a["depth"]]
    ratios = [w / n for w, n in zip(wanted, now) if w > 0 and n > 1e-9]
    if not ratios:
        raise SystemExit("give a width, a height or a depth above 0")
    if a["keep_proportions"]:
        s = [min(ratios)] * 3          # inside the box asked for
    else:
        s = [w / n if w > 0 and n > 1e-9 else 1.0 for w, n in zip(wanted, now)]
        if skinned and max(s) - min(s) > 1e-6:
            raise SystemExit("a rigged model keeps its proportions")
    move(objs, skinned, Matrix.Diagonal((s[0], s[2], s[1], 1.0)))
    return [f"scaled from {now} to {size(objs)} (width, height, depth in metres)"]


def _bake_onto(source, target, size):
    """The colour, roughness, metalness and relief of `source` painted onto `target`'s UVs."""
    import rebuild

    if not rebuild._bakeable(source):
        raise SystemExit("only opaque, non-glowing materials can be baked")
    rebuild._bake(source, target, size, source.dimensions.length)
    bpy.data.objects.remove(source, do_unlink=True)


def watertight(objs, skinned, a):
    """One closed skin around everything (voxel remesh). UVs and textures do not survive it,
    unless they are baked back on from a copy made before."""
    if skinned:
        raise SystemExit("a rigged model is not remeshed: close it before rigging")
    obj = common.join(objs)
    lo, hi = common.bounds([obj])
    diagonal = (hi - lo).length
    actions = []
    if a["flat_base"]:
        floor = lo.z + (hi.z - lo.z) * a["base_depth"] / 100
        for v in obj.data.vertices:
            v.co.z = max(v.co.z, floor)
        actions.append(f"cut the lowest {a['base_depth']}% flat")
    source = None
    if a.get("keep_textures"):
        source = obj.copy()
        source.data = obj.data.copy()
        bpy.context.scene.collection.objects.link(source)
    mod = obj.modifiers.new("close", "REMESH")
    mod.mode, mod.voxel_size = "VOXEL", diagonal * a["voxel_percent"] / 100
    common.select_only([obj])
    bpy.ops.object.modifier_apply(modifier=mod.name)
    if not obj.data.polygons:
        raise SystemExit("the remesh left nothing: use a smaller voxel size")
    obj.data.materials.clear()
    made = f"remeshed with voxels of {a['voxel_percent']}% of its diagonal"
    if source is None:
        return actions + [made + "; textures were dropped"]
    while obj.data.uv_layers:
        obj.data.uv_layers.remove(obj.data.uv_layers[0])
    common.ensure_uvs(obj)
    _bake_onto(source, obj, a["texture_px"])
    return actions + [made + "; baked the textures back on"]


def _bring(path):
    """A second model, joined into one object."""
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    common.drop_bone_shapes()
    new = [o for o in bpy.context.scene.objects if o not in before]
    meshes = [o for o in new if o.type == "MESH"]
    if not meshes or any(o.type == "ARMATURE" for o in new):
        raise SystemExit("the second model has to be an unrigged mesh")
    common.apply_transforms(meshes)
    return common.join(meshes)


def bake(objs, skinned, a):
    """The detail of this model baked into textures of a lighter copy of it."""
    if skinned:
        raise SystemExit("bake before rigging")
    high = common.join(objs)
    low = _bring(a["other"])
    common.ensure_uvs(low)
    count = common.triangles([low])
    _bake_onto(high, low, a["texture_px"])
    return [f"baked onto the {count}-triangle mesh, at {a['texture_px']} pixels"]


# The side of the base a part is put on: (Blender axis, its direction)
SIDES = {"top": (2, 1), "bottom": (2, -1), "front": (1, -1), "back": (1, 1), "right": (0, 1), "left": (0, -1)}


def attach(objs, skinned, a):
    """Put the second model on a side of this one: found by a ray, so it rests on the surface."""
    lo, hi = common.bounds(objs)
    part = _bring(a["other"])
    if a["scale"] != 1:
        part.data.transform(Matrix.Scale(a["scale"], 4))
    bpy.context.view_layer.update()
    axis, sign = SIDES[a["side"]]
    others = [i for i in range(3) if i != axis]
    # Where on that side, from 0 to 1 across and along (or up) it.
    at = (lo + hi) / 2
    at[others[0]] = lo[others[0]] + (hi[others[0]] - lo[others[0]]) * a["across"]
    at[others[1]] = lo[others[1]] + (hi[others[1]] - lo[others[1]]) * a["along"]
    at[axis] = (hi if sign > 0 else lo)[axis] + sign * (hi - lo).length
    towards = Vector((0, 0, 0))
    towards[axis] = -sign
    hit, point, *_ = bpy.context.scene.ray_cast(bpy.context.evaluated_depsgraph_get(), at, towards)
    if not hit:
        raise SystemExit("there is no surface there: move it across or along")
    plo, phi = common.bounds([part])
    move_by = point - (plo + phi) / 2
    move_by[axis] = point[axis] - (plo if sign > 0 else phi)[axis] - sign * a["sink"]
    part.data.transform(Matrix.Translation(move_by))
    return [f"attached on the {a['side']}, {a['sink']} m into the surface"]


def pose(objs, skinned, a):
    """A rig wants the arms away from the body and the legs apart: measured, not judged."""
    at = points(objs)
    lo, hi = at.min(axis=0), at.max(axis=0)
    height = hi[2] - lo[2]

    def band(low, high):
        part = at[(at[:, 2] >= lo[2] + height * low) & (at[:, 2] < lo[2] + height * high)]
        return part[:, 0] if len(part) else np.zeros(1)

    span = float(np.ptp(band(0.55, 0.9))) / height
    hips = float(np.ptp(band(0.42, 0.52))) / height
    legs = band(0.02, 0.25)
    middle = (lo[0] + hi[0]) / 2
    apart = bool(len(legs)) and not np.any(np.abs(legs - middle) < height * 0.015)
    found = [f"the arms reach {span:.2f} of the height across"]
    if span < max(0.55, hips * 1.4):
        found.append("WARNING: the arms are close to the body; redraw it in a T-pose or an A-pose")
    if not apart:
        found.append("WARNING: the legs touch; a rig may bend them together")
    return found


def relief(a):
    """A slab whose height follows the brightness of a picture, which is also its colour."""
    common.empty_scene()
    picture = bpy.data.images.load(a["image"])
    w, h = picture.size
    across = min(a["detail"], w - 1, h * 4) if w >= h else max(2, round(min(a["detail"], h - 1) * w / h))
    along = max(2, round(across * h / w))
    pixels = np.empty(w * h * 4, dtype=np.float32)
    picture.pixels.foreach_get(pixels)
    pixels = pixels.reshape(h, w, 4)
    xs = np.linspace(0, w - 1, across + 1).astype(int)
    ys = np.linspace(0, h - 1, along + 1).astype(int)
    heights = pixels[np.ix_(ys, xs)][..., :3] @ np.array([0.2126, 0.7152, 0.0722])
    if a["invert"]:
        heights = 1 - heights
    width = a["width"]
    depth = width * h / w
    mesh = bmesh.new()
    uv = mesh.loops.layers.uv.new()
    top = [[mesh.verts.new(((i / across - 0.5) * width, (j / along - 0.5) * depth,
                            a["base"] + float(heights[j, i]) * a["height"]))
            for i in range(across + 1)] for j in range(along + 1)]
    floor = [[mesh.verts.new((v.co.x, v.co.y, 0.0)) for v in row] for row in top]

    def face(corners, coords):
        made = mesh.faces.new(corners)
        for loop, coord in zip(made.loops, coords):
            loop[uv].uv = coord

    for j in range(along):
        for i in range(across):
            cells = [(j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i)]
            coords = [(x / across, y / along) for y, x in cells]
            face([top[y][x] for y, x in cells], coords)
            face([floor[y][x] for y, x in reversed(cells)], list(reversed(coords)))
    rim = ([(0, i) for i in range(across)] + [(j, across) for j in range(along)]
           + [(along, i) for i in range(across, 0, -1)] + [(j, 0) for j in range(along, 0, -1)])
    for (j, i), (k, l) in zip(rim, rim[1:] + rim[:1]):
        face([floor[j][i], floor[k][l], top[k][l], top[j][i]],
             [(i / across, j / along), (l / across, k / along), (l / across, k / along), (i / across, j / along)])
    data = bpy.data.meshes.new("relief")
    mesh.to_mesh(data)
    mesh.free()
    obj = bpy.data.objects.new("relief", data)
    bpy.context.scene.collection.objects.link(obj)
    material = bpy.data.materials.new("relief")
    material.use_nodes = True
    tree = material.node_tree
    texture = tree.nodes.new("ShaderNodeTexImage")
    picture.pack()
    texture.image = picture
    bsdf = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Metallic"].default_value = 0.0
    tree.links.new(texture.outputs["Color"], bsdf.inputs["Base Color"])
    data.materials.append(material)
    return [f"made a relief of {across} by {along} squares, {a['height']} m high"]


def unwrap(objs, skinned, a):
    """New UVs. A picture drawn for the old ones would be scrambled, so it is taken off."""
    for o in objs:
        for layer in list(o.data.uv_layers):
            o.data.uv_layers.remove(layer)
        common.ensure_uvs(o)
    dropped = 0
    for mat in {m for o in objs for m in o.data.materials if m and m.use_nodes}:
        for node in [n for n in mat.node_tree.nodes if n.type == "TEX_IMAGE"]:
            mat.node_tree.nodes.remove(node)
            dropped += 1
    note = f"; took off {dropped} texture(s) that fitted the old UVs" if dropped else ""
    return ["made new UVs" + note]


def _source(socket):
    """The image behind a material input, and which of its channels, or (None, None)."""
    channel = None
    while socket is not None and socket.is_linked:
        link = socket.links[0]
        node = link.from_node
        if node.type == "TEX_IMAGE":
            return node.image, channel
        if node.type in ("SEPARATE_COLOR", "SEPRGB"):
            channel = list(node.outputs).index(link.from_socket)
        socket = next((i for i in node.inputs if i.is_linked), None)
    return None, None


def _occlusion(mat):
    for node in mat.node_tree.nodes:
        if node.type == "GROUP" and "Occlusion" in node.inputs:
            return node.inputs["Occlusion"]
    return None


def _write(pixels, width, height, path):
    """RGBA floats, bottom row first, saved as they are: no colour management."""
    image = bpy.data.images.new("map", width, height, alpha=True)
    image.pixels.foreach_set(pixels.astype(np.float32).ravel())
    image.filepath_raw, image.file_format = path, "PNG"
    image.save()
    bpy.data.images.remove(image)


def extract(objs, skinned, a):
    """The maps of the material on most of the model. A map it has none of is written flat, from
    the material's value."""
    faces = {}
    for o in objs:
        for p in o.data.polygons:
            if p.material_index < len(o.data.materials) and o.data.materials[p.material_index]:
                mat = o.data.materials[p.material_index]
                faces[mat] = faces.get(mat, 0) + 1
    if not faces:
        raise SystemExit("the model has no material")
    mat = max(faces, key=faces.get)
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if not bsdf:
        raise SystemExit("the material is not one with maps to take")
    sockets = {"base_color": bsdf.inputs["Base Color"], "roughness": bsdf.inputs["Roughness"],
               "metallic": bsdf.inputs["Metallic"], "normal": bsdf.inputs["Normal"], "ao": _occlusion(mat)}
    flat = []
    for name in MAPS:
        socket = sockets[name]
        image, channel = _source(socket) if socket else (None, None)
        path = os.path.join(a["output"], f"{name}.png")
        if image and image.size[0]:
            w, h = image.size
            pixels = np.empty(w * h * 4, dtype=np.float32)
            image.pixels.foreach_get(pixels)
            pixels = pixels.reshape(-1, 4)
            if channel is not None:
                pixels = np.stack([pixels[:, channel]] * 3 + [np.ones(len(pixels))], axis=1)
            _write(pixels, w, h, path)
            continue
        flat.append(name)
        if name == "normal":
            value = (0.5, 0.5, 1.0)
        elif name == "ao":
            value = (1.0, 1.0, 1.0)
        elif name == "base_color":   # held linear; a picture of it is in sRGB
            value = tuple(c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055
                          for c in socket.default_value[:3])
        else:
            value = (socket.default_value,) * 3
        _write(np.tile(np.array([*value, 1.0]), 16), 4, 4, path)
    notes = [f"took the maps of material {mat.name!r}"]
    if len(faces) > 1:
        notes.append(f"{len(faces) - 1} other material(s) were left")
    if flat:
        notes.append(f"no picture for {', '.join(flat)}: written as a flat value")
    return notes


def apply(objs, skinned, a):
    """One material on the whole model, made of the maps given."""
    mat = bpy.data.materials.new("applied")
    mat.use_nodes = True
    tree = mat.node_tree
    bsdf = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")

    def picture(path, colour=False):
        node = tree.nodes.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(path)
        if not colour:
            node.image.colorspace_settings.name = "Non-Color"
        return node

    given = a["maps"]
    if not given:
        raise SystemExit("connect at least one map")
    if "base_color" in given:
        tree.links.new(picture(given["base_color"], True).outputs["Color"], bsdf.inputs["Base Color"])
    for name, socket in (("roughness", "Roughness"), ("metallic", "Metallic")):
        if name in given:
            tree.links.new(picture(given[name]).outputs["Color"], bsdf.inputs[socket])
    if "metallic" not in given:
        bsdf.inputs["Metallic"].default_value = 0.0
    if "normal" in given:
        node = picture(given["normal"])
        if a["normal_convention"] == "directx":    # glTF reads green up
            w, h = node.image.size
            pixels = np.empty(w * h * 4, dtype=np.float32)
            node.image.pixels.foreach_get(pixels)
            pixels[1::4] = 1.0 - pixels[1::4]
            node.image.pixels.foreach_set(pixels)
            node.image.pack()
        bump = tree.nodes.new("ShaderNodeNormalMap")
        tree.links.new(node.outputs["Color"], bump.inputs["Color"])
        tree.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    if "ao" in given:  # the glTF exporter reads occlusion from a group of this name
        group = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
        group.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
        out = tree.nodes.new("ShaderNodeGroup")
        out.node_tree = group
        tree.links.new(picture(given["ao"]).outputs["Color"], out.inputs["Occlusion"])
    made = [o.name for o in objs if common.ensure_uvs(o)]
    for o in objs:
        o.data.materials.clear()
        o.data.materials.append(mat)
        for p in o.data.polygons:
            p.material_index = 0
    notes = [f"applied {', '.join(given)}"]
    return notes + (["the model had no UVs: made them"] if made else [])


def project(objs, skinned, a):
    """Pictures of the four sides, laid back onto the surface as its colour. They are framed as
    `render_views.py` frames them: orthographic, level, the model centred. Where no picture faces
    the surface (top, underside) it keeps its old colour. With `occlusion`, a picture paints only the vertices its camera can see."""
    lo, hi = common.bounds(objs)
    centre = (lo + hi) / 2
    scale = max((hi - lo).length / 2, 0.025) * 2.04
    turns = {"front": 0, "right": 90, "back": 180, "left": 270}
    pictures = {name: bpy.data.images.load(path) for name, path in a["views"].items()}
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 4
    hidden = a.get("occlusion", True)
    if hidden:
        _visibility(objs, {name: turns[name] for name in pictures}, scale)
    if a.get("map", "base_color") != "base_color":
        return _project_map(objs, a, pictures, turns, centre, scale, hidden)
    for obj in objs:
        mesh = obj.data
        kept = [layer.name for layer in mesh.uv_layers]
        new = mesh.uv_layers.new(name="projected")
        if new is None:
            raise SystemExit("the model already has eight UV layers")
        mesh.uv_layers.active = mesh.uv_layers["projected"]
        common.select_only([obj])
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.003)
        bpy.ops.object.mode_set(mode="OBJECT")
        target = bpy.data.images.new("painted", a["texture_px"], a["texture_px"], alpha=False)
        if not mesh.materials:
            mesh.materials.append(bpy.data.materials.new("painted"))
        for slot, old in enumerate(mesh.materials):
            mat = old.copy() if old else bpy.data.materials.new("painted")
            mesh.materials[slot] = mat
            _projector(mat, pictures, turns, centre, scale, float(a["sharpness"]), target, hidden)
        if kept:  # the old textures are read through the old layer while the new one is baked
            mesh.uv_layers[kept[0]].active_render = True
        mesh.uv_layers.active = mesh.uv_layers["projected"]
        bpy.ops.object.bake(type="EMIT", margin=8, use_clear=True)
        target.pack()
        for name in kept:
            mesh.uv_layers.remove(mesh.uv_layers[name])
        mesh.uv_layers["projected"].active_render = True
        painted = bpy.data.materials.new("painted")
        painted.use_nodes = True
        nodes = painted.node_tree.nodes
        shader = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
        texture = nodes.new("ShaderNodeTexImage")
        texture.image = target
        painted.node_tree.links.new(texture.outputs["Color"], shader.inputs["Base Color"])
        shader.inputs["Roughness"].default_value = 0.8
        shader.inputs["Metallic"].default_value = 0.0
        mesh.materials.clear()
        mesh.materials.append(painted)
        for polygon in mesh.polygons:
            polygon.material_index = 0
    return [f"painted the colour from {', '.join(a['views'])}; other texture maps were dropped"]


def _project_map(objs, a, pictures, turns, centre, scale, hidden):
    """Roughness or metalness from pictures of the sides: laid on the model's own UVs, and only that
    socket of its materials changes."""
    socket = {"roughness": "Roughness", "metallic": "Metallic"}[a["map"]]
    for image in pictures.values():
        image.colorspace_settings.name = "Non-Color"
    for obj in objs:
        mesh = obj.data
        common.ensure_uvs(obj)
        if not mesh.materials:
            raise SystemExit("the model has no material: paint it first")
        target = bpy.data.images.new(a["map"], a["texture_px"], a["texture_px"], alpha=False)
        target.colorspace_settings.name = "Non-Color"
        kept = []
        for slot, old in enumerate(mesh.materials):
            keep = old.copy()
            baked = old.copy()
            _projector(baked, pictures, turns, centre, scale, float(a["sharpness"]), target, hidden, socket)
            mesh.materials[slot] = baked
            kept.append(keep)
        common.select_only([obj])
        bpy.ops.object.bake(type="EMIT", margin=8, use_clear=True)
        target.pack()
        for slot, mat in enumerate(kept):
            tree = mat.node_tree
            shader = next((n for n in tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if shader:
                texture = tree.nodes.new("ShaderNodeTexImage")
                texture.image = target
                tree.links.new(texture.outputs["Color"], shader.inputs[socket])
            mesh.materials[slot] = mat
    return [f"painted the {a['map']} from {', '.join(a['views'])}"]


def _visibility(objs, turns, scale):
    """Give every vertex, for each picture, 1 when nothing stands between it and that camera."""
    points, faces = [], []
    for obj in objs:
        start = len(points)
        points += [obj.matrix_world @ v.co for v in obj.data.vertices]
        faces += [[start + i for i in p.vertices] for p in obj.data.polygons]
    tree = BVHTree.FromPolygons(points, faces)
    off = scale * 1e-4  # past the faces that share the vertex
    for name, turn in turns.items():
        way = Vector((math.sin(math.radians(turn)), -math.cos(math.radians(turn)), 0.0))
        for obj in objs:
            normals = obj.data.vertex_normals
            turned = obj.matrix_world.to_3x3()
            found = [0.0 if tree.ray_cast(obj.matrix_world @ v.co + (turned @ normals[v.index].vector
                                          + way).normalized() * off, way)[0] else 1.0 for v in obj.data.vertices]
            old = obj.data.attributes.get(f"seen_{name}")
            if old:
                obj.data.attributes.remove(old)
            obj.data.attributes.new(f"seen_{name}", "FLOAT", "POINT").data.foreach_set("value", found)


def _projector(mat, pictures, turns, centre, scale, sharpness, target, hidden, socket="Base Color"):
    """Rewire a material to glow with what the pictures say its surface looks like."""
    mat.use_nodes = True
    tree = mat.node_tree
    nodes, link = tree.nodes, tree.links.new
    principled = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
    base = principled.inputs[socket] if principled else None
    fallback = base.links[0].from_socket if base is not None and base.is_linked else None
    value = base.default_value if base is not None else 0.5
    plain = (value,) * 3 if isinstance(value, float) else tuple(value)[:3]

    def math_node(operation, x, y=None, vector=False):
        node = nodes.new("ShaderNodeVectorMath" if vector else "ShaderNodeMath")
        node.operation = operation
        for socket, value in zip(node.inputs, (x, y)):
            if value is None:
                continue
            if hasattr(value, "is_output"):
                link(value, socket)
            else:
                socket.default_value = value
        return node.outputs["Value" if operation == "DOT_PRODUCT" or not vector else "Vector"]

    geometry = nodes.new("ShaderNodeNewGeometry")
    offset = math_node("SUBTRACT", geometry.outputs["Position"], tuple(centre), vector=True)
    colour, total = None, None
    for name, image in pictures.items():
        turn = math.radians(turns[name])
        way = (math.sin(turn), -math.cos(turn), 0.0)
        right = (math.cos(turn), math.sin(turn), 0.0)
        u = math_node("ADD", math_node("DIVIDE", math_node("DOT_PRODUCT", offset, right, vector=True), scale), 0.5)
        v = math_node("ADD", math_node("DIVIDE", math_node("DOT_PRODUCT", offset, (0, 0, 1), vector=True), scale),
                      0.5)
        uv = nodes.new("ShaderNodeCombineXYZ")
        link(u, uv.inputs["X"])
        link(v, uv.inputs["Y"])
        sample = nodes.new("ShaderNodeTexImage")
        sample.image, sample.extension = image, "EXTEND"
        link(uv.outputs["Vector"], sample.inputs["Vector"])
        facing = math_node("MAXIMUM", math_node("DOT_PRODUCT", geometry.outputs["Normal"], way, vector=True), 0.0)
        weight = math_node("MULTIPLY", math_node("POWER", facing, sharpness), sample.outputs["Alpha"])
        if hidden:
            seen = nodes.new("ShaderNodeAttribute")
            seen.attribute_name = f"seen_{name}"
            weight = math_node("MULTIPLY", weight, seen.outputs["Fac"])
        part = nodes.new("ShaderNodeVectorMath")
        part.operation = "SCALE"
        link(sample.outputs["Color"], part.inputs["Vector"])
        link(weight, part.inputs["Scale"])
        colour = part.outputs["Vector"] if colour is None else math_node("ADD", colour, part.outputs["Vector"],
                                                                        vector=True)
        total = weight if total is None else math_node("ADD", total, weight)
    # A little of the old colour, so that a surface no picture faces has something.
    old = nodes.new("ShaderNodeVectorMath")
    old.operation = "SCALE"
    if fallback:
        link(fallback, old.inputs["Vector"])
    else:
        old.inputs["Vector"].default_value = plain
    old.inputs["Scale"].default_value = 0.002
    colour = math_node("ADD", colour, old.outputs["Vector"], vector=True)
    total = math_node("ADD", total, 0.002)
    mixed = nodes.new("ShaderNodeVectorMath")
    mixed.operation = "SCALE"
    link(colour, mixed.inputs["Vector"])
    link(math_node("DIVIDE", 1.0, total), mixed.inputs["Scale"])
    glow = nodes.new("ShaderNodeEmission")
    link(mixed.outputs["Vector"], glow.inputs["Color"])
    output = next((n for n in nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None) \
        or nodes.new("ShaderNodeOutputMaterial")
    link(glow.outputs["Emission"], output.inputs["Surface"])
    into = nodes.new("ShaderNodeTexImage")
    into.image = target
    nodes.active = into


OPS = {"origin": origin, "face": face, "level": level, "fit": fit, "watertight": watertight, "unwrap": unwrap,
       "extract": extract, "apply": apply, "bake": bake, "attach": attach, "pose": pose,
       "project": project}

a = common.args()
if a["op"] == "relief":   # made from a picture: there is no model to load
    skinned, actions = False, relief(a)
else:
    objs, skinned = load(a["input"])
    actions = OPS[a["op"]](objs, skinned, a)
objs = common.mesh_objects()
if a["op"] != "extract":
    common.export_glb(a["output"])
common.write_report(a["report"], {"blender": bpy.app.version_string, "skinned": skinned, "actions": actions,
                                  "after": {"triangles": common.triangles(objs), "size_m": size(objs),
                                            "min_m": bounds(objs)[0], "max_m": bounds(objs)[1],
                                            "open_or_non_manifold_edges": common.non_manifold_edges(objs)}})
