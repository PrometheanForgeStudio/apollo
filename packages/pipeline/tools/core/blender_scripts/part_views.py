"""Picture a model from around it and note which face each pixel shows. Run by Blender.

Args (JSON): input (GLB), output (an .npz: pictures, faces seen per pixel, which faces touch, and
their areas), size, report.
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402
from mathutils.geometry import barycentric_transform  # noqa: E402

import common  # noqa: E402
import parts_common  # noqa: E402


def texture_of(material):
    """The pixels of a material's base colour picture, or its plain colour."""
    if material and material.use_nodes:
        for node in material.node_tree.nodes:
            if node.type == "BSDF_PRINCIPLED":
                colour = node.inputs["Base Color"]
                if colour.is_linked and (image := getattr(colour.links[0].from_node, "image", None)):
                    w, h = image.size
                    pixels = np.empty(w * h * 4, np.float32)
                    image.pixels.foreach_get(pixels)
                    return pixels.reshape(h, w, 4)[..., :3]
                return np.array(colour.default_value[:3], np.float32) ** (1 / 2.2)
    return np.array([0.7, 0.7, 0.7], np.float32)


a = common.args()
obj = parts_common.load(a["input"])
mesh = obj.data
mesh.calc_loop_triangles()
points = [v.co.copy() for v in mesh.vertices]
faces = [list(p.vertices) for p in mesh.polygons]
tree = BVHTree.FromPolygons(points, faces)
textures = [texture_of(m) for m in mesh.materials] or [texture_of(None)]
uvs = mesh.uv_layers.active.data if mesh.uv_layers.active else None

low = Vector([min(p[i] for p in points) for i in range(3)])
high = Vector([max(p[i] for p in points) for i in range(3)])
centre, radius = (low + high) / 2, max((high - low).length / 2, 1e-6)
size = int(a.get("size", 512))
views = [(azimuth, 20) for azimuth in range(0, 360, 45)] + [(0, 89), (0, -89)]
pictures = np.full((len(views), size, size, 3), 255, np.uint8)
seen = np.full((len(views), size, size), -1, np.int32)
for v, (azimuth, elevation) in enumerate(views):
    az, el = math.radians(azimuth), math.radians(elevation)
    toward = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))  # to the eye
    right = Vector((math.cos(az), math.sin(az), 0))
    up = toward.cross(right).normalized()
    light = (toward + up * 0.6 + right * 0.3).normalized()
    for row in range(size):
        for column in range(size):
            x, y = ((column + 0.5) / size * 2 - 1) * radius, (1 - (row + 0.5) / size * 2) * radius
            hit, normal, face, _ = tree.ray_cast(centre + toward * radius * 3 + right * x + up * y, -toward)
            if face is None:
                continue
            seen[v, row, column] = face
            polygon = mesh.polygons[face]
            colour = textures[min(polygon.material_index, len(textures) - 1)]
            if colour.ndim == 3:
                if uvs is None:
                    colour = np.array([0.7, 0.7, 0.7], np.float32)
                else:
                    loops = list(polygon.loop_indices)[:3]
                    at = barycentric_transform(hit, *(points[i] for i in faces[face][:3]),
                                               *(uvs[i].uv.to_3d() for i in loops))
                    h, w = colour.shape[:2]
                    colour = colour[int(at.y % 1 * h) % h, int(at.x % 1 * w) % w]
            shade = 0.45 + 0.55 * abs(normal.dot(light))
            pictures[v, row, column] = np.clip(colour * shade * 255, 0, 255)

# A dense model has many more faces than the pictures have pixels, so faces are judged in small
# patches: those whose middles share a cell of a grid over the model.
middles = np.array([p.center for p in mesh.polygons], np.float32)
step = radius * 2 / 160
_, patch = np.unique(np.floor((middles - np.array(low, np.float32)) / step).astype(np.int32), axis=0,
                     return_inverse=True)
np.savez_compressed(a["output"], pictures=pictures, seen=seen, touching=parts_common.touching(mesh),
                    areas=np.array([p.area for p in mesh.polygons], np.float32),
                    patch=patch.reshape(-1).astype(np.int32))
common.write_report(a["report"], {"blender": bpy.app.version_string, "faces": len(faces), "views": len(views)})
