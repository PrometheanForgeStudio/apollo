"""Paint a model from pictures of its sides: the `mesh.project-views` node."""

from __future__ import annotations

from tools.core.workflow.catalog.shared import RIGGED
from tools.core.workflow.node_type import NodeType


TYPE = "mesh.project-views"


NODE = NodeType(
    "mesh.project-views",
    "blender-mesh-tools",
    inputs={"mesh": "mesh", "front": "image", "right": "image", "back": "image", "left": "image"},
    optional_inputs=("right", "back", "left"),
    outputs=RIGGED,
    params={"texture_px": int, "sharpness": float, "occlusion": bool, "map": str},
    defaults={"texture_px": 2048, "sharpness": 4.0, "occlusion": True, "map": "base_color"},
    choices={"map": ("base_color", "roughness", "metallic")},
    limits={"texture_px": (256, 4096), "sharpness": (1, 16)},
    title="Paint from pictures of the sides",
    marks="processed",
    timeout_s=900,
)
