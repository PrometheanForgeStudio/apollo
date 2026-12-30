"""One mesh operation of a workflow node. Run by Blender:

    blender -b --factory-startup --python-exit-code 1 --python mesh_tools.py -- '<json>'

Args (JSON): op, input, report, output (a GLB; for `extract` the folder for the maps) and the
operation's own. Axes are the ones glTF and game engines show: Y up, the front toward +Z.
Blender's are Z up with the front toward -Y; only this file has to know.
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

import bmesh  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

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


def origin(objs, skinned, a):
    """Move the model so the chosen point of it is at the origin, axis by axis."""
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


def watertight(objs, skinned, a):
    """One closed skin around everything (voxel remesh). UVs and textures do not survive it."""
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
    mod = obj.modifiers.new("close", "REMESH")
    mod.mode, mod.voxel_size = "VOXEL", diagonal * a["voxel_percent"] / 100
    common.select_only([obj])
    bpy.ops.object.modifier_apply(modifier=mod.name)
    if not obj.data.polygons:
        raise SystemExit("the remesh left nothing: use a smaller voxel size")
    obj.data.materials.clear()
    return actions + [f"remeshed with voxels of {a['voxel_percent']}% of its diagonal; textures were dropped"]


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


OPS = {"origin": origin, "face": face, "level": level, "fit": fit, "watertight": watertight, "unwrap": unwrap,
       "extract": extract, "apply": apply}

a = common.args()
objs, skinned = load(a["input"])
actions = OPS[a["op"]](objs, skinned, a)
objs = common.mesh_objects()
if a["op"] != "extract":
    common.export_glb(a["output"])
common.write_report(a["report"], {"blender": bpy.app.version_string, "skinned": skinned, "actions": actions,
                                  "after": {"triangles": common.triangles(objs), "size_m": size(objs),
                                            "min_m": bounds(objs)[0], "max_m": bounds(objs)[1],
                                            "open_or_non_manifold_edges": common.non_manifold_edges(objs)}})
