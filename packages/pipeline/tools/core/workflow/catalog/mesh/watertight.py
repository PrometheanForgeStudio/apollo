"""Close the holes: the `mesh.watertight` node."""

from __future__ import annotations

from tools.core.workflow.catalog.shared import RIGGED
from tools.core.workflow.node_type import NodeType


TYPE = "mesh.watertight"


NODE = NodeType(
    "mesh.watertight",
    "blender-mesh-tools",
    inputs={"mesh": "mesh"},
    outputs=RIGGED,
    params={"voxel_percent": float, "flat_base": bool, "base_depth": float, "keep_textures": bool,
            "texture_px": int},
    defaults={"voxel_percent": 0.5, "flat_base": False, "base_depth": 0.3, "keep_textures": False,
              "texture_px": 1024},
    limits={"voxel_percent": (0.1, 5), "base_depth": (0, 50), "texture_px": (128, 4096)},
    title="Close the holes",
    marks="processed",
    timeout_s=900,
)
