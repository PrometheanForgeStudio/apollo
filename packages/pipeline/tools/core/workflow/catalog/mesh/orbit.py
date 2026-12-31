"""A camera goes round a model: the `mesh.orbit` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "mesh.orbit"


NODE = NodeType(
    "render.orbit",
    "blender-views",
    inputs={"mesh": "mesh"},
    outputs={"list": ("list", "list")},
    params={"frames": int, "size": int, "elevation": float, "transparent": bool},
    defaults={"frames": 36, "size": 512, "elevation": 15.0, "transparent": False},
    limits={"frames": (4, 180), "size": (64, 1024), "elevation": (-89, 89)},
    title="Orbit a model",
    marks="processed",
    timeout_s=1800,
    preview=True,
)
