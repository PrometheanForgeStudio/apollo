"""Read a binary glTF (GLB) and measure it: no dependencies, works anywhere Python does.

It reads what validation needs (counts, attributes, bounds, materials, images, index ranges,
skins, animations) and reports structural errors it finds on the way. It is not a full glTF
validator; Khronos glTF-Validator remains the reference (see docs/ASSET_QUALITY.md).
"""

from muse.glb.container import CHUNK_BIN, CHUNK_JSON, GLB_MAGIC, GlbError, load
from muse.glb.edit import drop_animations, rename_nodes, rigid_parts, turn
from muse.glb.geometry import mat_mul, node_matrix, transform
from muse.glb.paint import painted_textures, repaint
from muse.glb.report import GlbReport, ImageInfo, Primitive, accessor_view, image_size, read
from muse.glb.symmetry import symmetry_yaw

__all__ = ["CHUNK_BIN", "CHUNK_JSON", "GLB_MAGIC", "GlbError", "GlbReport", "ImageInfo", "Primitive",
           "accessor_view", "drop_animations", "image_size", "load", "mat_mul", "node_matrix", "painted_textures",
           "read", "rename_nodes", "repaint", "rigid_parts", "symmetry_yaw", "transform", "turn"]
