"""Bake detail onto a lighter mesh: the `mesh.bake` node."""

from __future__ import annotations

from tools.core.workflow.catalog.shared import RIGGED
from tools.core.workflow.node_type import NodeType


TYPE = "mesh.bake"


NODE = NodeType(
    "mesh.bake",
    "blender-mesh-tools",
    inputs={"mesh": "mesh", "low": "mesh"},
    outputs=RIGGED,
    params={"texture_px": int},
    defaults={"texture_px": 1024},
    limits={"texture_px": (128, 4096)},
    title="Bake detail onto a lighter mesh",
    marks="processed",
    timeout_s=1800,
)
