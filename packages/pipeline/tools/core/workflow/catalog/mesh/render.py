"""A model pictured from its four sides: the `mesh.render` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "mesh.render"


NODE = NodeType(
    "render.views",
    "blender-views",
    inputs={"mesh": "mesh"},
    outputs={name: ("image", name) for name in ("front", "right", "back", "left")},
    params={"size": int, "elevation": float, "lens": str},
    defaults={"size": 512, "elevation": 0.0, "lens": "perspective"},
    choices={"lens": ("perspective", "orthographic")},
    limits={"size": (64, 2048), "elevation": (-89, 89)},
    title="Picture the sides",
    marks="processed",
    timeout_s=900,
    preview=True,
)
