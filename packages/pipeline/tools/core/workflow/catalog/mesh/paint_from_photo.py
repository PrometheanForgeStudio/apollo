"""Paint from the picture: the `mesh.paint-from-photo` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "mesh.paint-from-photo"


NODE = NodeType(
    "mesh.paint-from-photo",
    "pixel-match",
    inputs={"mesh": "mesh", "cameras": "json", "picture": "image", "picture_back": "image"},
    optional_inputs=("picture_back",),
    outputs={"mesh": ("mesh", "mesh")},
    title="Paint from the picture",
    marks="generated",
    timeout_s=1800,
)
