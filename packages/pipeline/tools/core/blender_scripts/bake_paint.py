"""Bake a repainted copy of a model's shape onto the model's own UVs. Run by Blender:
blender -b --factory-startup --python this -- '<json>'

Args (JSON): target (the finished model), source (the same shape painted anew, as the engine wrote
it), placement (4x4 the target's processing moved the model by), images ({"colour"|"orm":
{path, format, width, height}}), report. Only image files are written: the model is not exported.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

import bpy  # noqa: E402
from mathutils import Matrix  # noqa: E402

import common  # noqa: E402
import rebuild  # noqa: E402

a = common.args()
common.empty_scene()


def load(path):
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    common.drop_bone_shapes()
    objs = [o for o in bpy.context.scene.objects if o not in before and o.type == "MESH"]
    if not objs:
        raise SystemExit(f"{os.path.basename(path)} has no mesh")
    common.apply_transforms(objs)
    return common.join(objs) if len(objs) > 1 else objs[0]


target = load(a["target"])
source = load(a["source"])
source.data.transform(Matrix(a["placement"]))
source.data.update()
bpy.context.view_layer.update()

scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 1
material = bpy.data.materials.new("baked")
material.use_nodes = True
target.data.materials.clear()
target.data.materials.append(material)
common.select_only([source, target], active=target)
diagonal = target.dimensions.length

for role, wanted in a["images"].items():
    image = bpy.data.images.new(role, wanted["width"], wanted["height"], alpha=False)
    if role == "orm":
        image.colorspace_settings.name = "Non-Color"
    node = material.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = image
    material.node_tree.nodes.active = node
    rebuild._emit(source, "colour" if role == "colour" else "orm")
    bpy.ops.object.bake(type="EMIT", use_selected_to_active=True, cage_extrusion=diagonal * 0.01,
                        max_ray_distance=diagonal * 0.04, margin=8, use_clear=True)
    image.filepath_raw = wanted["path"]
    image.file_format = wanted["format"]
    image.save()

common.write_report(a["report"], {"baked": sorted(a["images"])})
