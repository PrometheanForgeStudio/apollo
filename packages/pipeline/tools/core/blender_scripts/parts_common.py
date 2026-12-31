"""What picturing a model and splitting it share: both must see its faces in the same order."""

import bpy
import numpy as np

import common


def load(path: str):
    """The model's meshes as one object, in the world's coordinates."""
    common.empty_scene()
    bpy.ops.import_scene.gltf(filepath=path)
    common.drop_bone_shapes()
    objs = common.mesh_objects()
    if not objs:
        raise SystemExit("split_parts: the model has no mesh")
    matrices = {o: o.matrix_world.copy() for o in objs}
    for o in objs:
        o.parent = None
        o.data = o.data.copy()
        o.data.transform(matrices[o])
        o.matrix_world.identity()
    common.select_only(objs, objs[0])
    if len(objs) > 1:
        bpy.ops.object.join()
    return bpy.context.view_layer.objects.active


def touching(mesh) -> np.ndarray:
    """Pairs of faces that share an edge. Corners at one place count as one: files split them at seams."""
    span = max((max(v.co[i] for v in mesh.vertices) - min(v.co[i] for v in mesh.vertices)) for i in range(3))
    step = max(span, 1e-6) * 1e-5
    at = {}
    corner = [at.setdefault(tuple(round(c / step) for c in v.co), len(at)) for v in mesh.vertices]
    edges, pairs = {}, []
    for number, polygon in enumerate(mesh.polygons):
        ring = [corner[i] for i in polygon.vertices]
        for a, b in zip(ring, ring[1:] + ring[:1]):
            key = (a, b) if a < b else (b, a)
            if key in edges:
                pairs.append((edges[key], number))
            else:
                edges[key] = number
    return np.array(pairs, np.int32).reshape(-1, 2)
