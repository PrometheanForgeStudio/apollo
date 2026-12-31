"""Depth and normals of a picture: the `image.depth` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "image.depth"


NODE = NodeType(
    "image.depth",
    "metric3d",
    inputs={"image": "image"},
    outputs={"depth": ("image", "depth"), "normal": ("image", "normal")},
    title="Estimate depth and normals",
    marks="processed",
    preview=True,
)
