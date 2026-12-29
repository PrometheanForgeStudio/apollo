"""Preview thumbnail: the `mesh.preview` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "mesh.preview"


NODE = NodeType(
    "render.preview.png",
    "blender-thumbnail",
    inputs={"mesh": "mesh"},
    outputs={"png": ("image", "png")},
    params={"size": int},
    defaults={"size": 512},
    title="Preview thumbnail",
    timeout_s=600,
    optional=True,
    preview=True,
)
