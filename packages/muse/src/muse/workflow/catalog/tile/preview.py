"""See a tile repeated: the `tile.preview` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "tile.preview"


NODE = NodeType(
    "tile.preview",
    "2d",
    inputs={"image": "image"},
    outputs={"image": ("image", "image")},
    params={"times": int},
    defaults={"times": 3},
    title="See a tile repeated",
    marks="processed",
)
