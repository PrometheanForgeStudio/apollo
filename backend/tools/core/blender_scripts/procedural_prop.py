"""Build a prop from a recipe, deterministically from a seed. Run by Blender (see process_mesh.py).

Args (JSON): recipe ("crate" | "barrel" | "rock"), seed (int), height_m (float), output, report.
The same recipe, seed and Blender version give the same mesh; the recipe source is the editable source.
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(__file__))

import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Vector, noise  # noqa: E402

import common  # noqa: E402

a = common.args()
rng = random.Random(int(a.get("seed", 1)))
h = float(a.get("height_m") or 1.0)
common.empty_scene()
parts = []


def box(name, size, loc, mat):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    o.data.materials.append(mat)
    parts.append(o)
    return o


def crate():
    w = h * rng.uniform(0.95, 1.1)
    d = h * rng.uniform(0.95, 1.1)
    wood = common.material("crate_wood", (0.42 + rng.uniform(-0.05, 0.05), 0.27, 0.13), roughness=0.75)
    frame = common.material("crate_frame", (0.28, 0.17, 0.08), roughness=0.8)
    core = box("crate_core", (w * 0.94, d * 0.94, h * 0.94), (0, 0, h / 2), wood)
    bev = core.modifiers.new("bevel", "BEVEL")
    bev.width = h * 0.01
    t = h * 0.07
    for sx in (-1, 1):
        for sy in (-1, 1):
            box("post", (t, t, h), (sx * (w - t) / 2, sy * (d - t) / 2, h / 2), frame)
    for z in (t / 2, h - t / 2):
        for sy in (-1, 1):
            box("rail_x", (w, t, t), (0, sy * (d - t) / 2, z), frame)
        for sx in (-1, 1):
            box("rail_y", (t, d, t), (sx * (w - t) / 2, 0, z), frame)


def barrel():
    r = h * 0.32 * rng.uniform(0.95, 1.05)
    bulge = rng.uniform(0.1, 0.16)
    wood = common.material("barrel_wood", (0.45, 0.28 + rng.uniform(-0.04, 0.04), 0.14), roughness=0.7)
    metal = common.material("barrel_hoop", (0.35, 0.35, 0.36), roughness=0.35, metallic=1.0)
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=r, depth=h, location=(0, 0, h / 2))
    body = bpy.context.active_object
    body.name = "barrel_body"
    body.data.materials.append(wood)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.subdivide(number_cuts=6)
    bpy.ops.object.mode_set(mode="OBJECT")
    for v in body.data.vertices:
        z = v.co.z / h  # -0.5..0.5
        k = 1 + bulge * math.cos(z * math.pi)
        if abs(v.co.x) > 1e-6 or abs(v.co.y) > 1e-6:
            v.co.x *= k
            v.co.y *= k
    parts.append(body)
    for z in (0.12, 0.35, 0.65, 0.88):
        k = 1 + bulge * math.cos((z - 0.5) * math.pi)
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=r * k * 1.02, depth=h * 0.04, location=(0, 0, z * h))
        hoop = bpy.context.active_object
        hoop.name = "hoop"
        hoop.data.materials.append(metal)
        parts.append(hoop)


def rock():
    stone = common.material("rock_stone", (0.38, 0.37, 0.35), roughness=0.9)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=0.5, location=(0, 0, 0))
    o = bpy.context.active_object
    o.name = "rock"
    o.data.materials.append(stone)
    offset = Vector((rng.uniform(0, 100), rng.uniform(0, 100), rng.uniform(0, 100)))
    squash = Vector((rng.uniform(0.9, 1.4), rng.uniform(0.8, 1.2), rng.uniform(0.55, 0.8)))
    for v in o.data.vertices:
        n = noise.fractal(v.co * 2.2 + offset, 0.6, 2.0, 4)
        v.co = v.co * (1 + 0.28 * n)
        v.co = Vector((v.co.x * squash.x, v.co.y * squash.y, v.co.z * squash.z))
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    bm.free()
    for p in o.data.polygons:
        p.use_smooth = True
    o.scale = (h / squash.z, h / squash.z, h / squash.z)
    parts.append(o)


def pallet():
    w = h * rng.uniform(1.6, 2.4)
    d = h * rng.uniform(1.0, 1.6)
    plank = h * 0.06
    wood = common.material("pallet_wood", (0.42 + rng.uniform(-0.06, 0.06),
                                           0.30 + rng.uniform(-0.05, 0.05),
                                           0.20 + rng.uniform(-0.04, 0.04)), roughness=0.85)
    box("pallet_base", (w, d, plank), (0, 0, plank / 2), wood)
    b = plank * 4
    bh = h - plank
    for sx in (-1, 1):
        for sy in (-1, 1):
            box("block", (b, b, bh), (sx * (w - b) / 2, sy * (d - b) / 2, plank + bh / 2), wood)
    for i in range(3):
        off = -d / 2 + plank * 1.5 + i * (d - plank * 3) / 2
        box("slat", (w, plank, plank), (0, off, plank + bh), wood)


def sack():
    cloth = common.material("sack_cloth", (0.60 + rng.uniform(-0.05, 0.05),
                                           0.55 + rng.uniform(-0.05, 0.05),
                                           0.45 + rng.uniform(-0.05, 0.05)), roughness=0.95)
    r = h * 0.3 * rng.uniform(0.9, 1.1)
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=r, depth=h, location=(0, 0, h / 2))
    o = bpy.context.active_object
    o.name = "sack"
    o.data.materials.append(cloth)
    offset = Vector((rng.uniform(0, 100), rng.uniform(0, 100), rng.uniform(0, 100)))
    squash = Vector((rng.uniform(0.9, 1.1), rng.uniform(0.9, 1.1), rng.uniform(0.55, 0.8)))
    for v in o.data.vertices:
        n = noise.fractal(v.co * 2.2 + offset, 0.6, 2.0, 4)
        v.co = v.co * (1 + 0.25 * n)
        v.co = Vector((v.co.x * squash.x, v.co.y * squash.y, v.co.z * squash.z))
    o.scale = (h / squash.z, h / squash.z, h / squash.z)
    parts.append(o)


def lantern():
    glass = common.material("lantern_glass", (0.65 + rng.uniform(-0.05, 0.05),
                                              0.78 + rng.uniform(-0.05, 0.05),
                                              0.90 + rng.uniform(-0.04, 0.04)), roughness=0.15)
    brass = common.material("lantern_brass", (0.72 + rng.uniform(-0.05, 0.05),
                                              0.52 + rng.uniform(-0.05, 0.05),
                                              0.14 + rng.uniform(-0.04, 0.04)), roughness=0.35, metallic=1.0)
    r = h * 0.2 * rng.uniform(0.9, 1.1)
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=r, depth=h * 0.62, location=(0, 0, h * 0.31))
    o = bpy.context.active_object
    o.name = "lantern_body"
    o.data.materials.append(glass)
    parts.append(o)
    cap = h * 0.05
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=r * 1.08, depth=cap,
                                        location=(0, 0, h * 0.62 + cap / 2))
    o = bpy.context.active_object
    o.name = "lantern_cap_top"
    o.data.materials.append(brass)
    parts.append(o)
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=r * 1.08, depth=cap,
                                        location=(0, 0, h * 0.31 - cap / 2))
    o = bpy.context.active_object
    o.name = "lantern_cap_bot"
    o.data.materials.append(brass)
    parts.append(o)


def crystal():
    mineral = common.material("crystal", (0.70 + rng.uniform(-0.05, 0.05),
                                          0.90 + rng.uniform(-0.05, 0.05),
                                          1.00 + rng.uniform(-0.04, 0.04)), roughness=0.05, metallic=0.1)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=0.5, location=(0, 0, h / 2))
    o = bpy.context.active_object
    o.name = "crystal"
    o.data.materials.append(mineral)
    stretch = Vector((rng.uniform(0.2, 0.35), rng.uniform(0.2, 0.35), rng.uniform(1.8, 2.8)))
    offset = Vector((rng.uniform(0, 100), rng.uniform(0, 100), rng.uniform(0, 100)))
    for v in o.data.vertices:
        n = noise.fractal(v.co * 2.2 + offset, 0.6, 2.0, 4)
        v.co = v.co * (1 + 0.2 * n)
        v.co = Vector((v.co.x * stretch.x, v.co.y * stretch.y, v.co.z * stretch.z))
    o.scale = (h / stretch.z, h / stretch.z, h / stretch.z)
    parts.append(o)


RECIPES = {"crate": crate, "barrel": barrel, "rock": rock,
           "pallet": pallet, "sack": sack, "lantern": lantern, "crystal": crystal}
recipe = a.get("recipe", "crate")
if recipe not in RECIPES:
    raise SystemExit(f"unknown recipe {recipe!r}; known: {', '.join(RECIPES)}")
RECIPES[recipe]()
for o in parts:
    for m in o.modifiers:
        common.select_only([o])
        bpy.ops.object.modifier_apply(modifier=m.name)
common.apply_transforms(parts)
for o in parts:
    common.ensure_uvs(o)
obj = common.join(parts)
obj.name = a.get("name") or recipe
common.origin_to_base(obj)
lo, hi = common.bounds([obj])
common.export_glb(a["output"])
common.write_report(a["report"], {"blender": bpy.app.version_string, "recipe": recipe, "seed": a.get("seed"),
                                  "triangles": common.triangles([obj]), "size_m": [round(v, 5) for v in (hi - lo)]})
