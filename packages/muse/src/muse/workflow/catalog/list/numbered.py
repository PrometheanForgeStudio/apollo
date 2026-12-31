"""A numbered sheet of a list: the `list.numbered` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "list.numbered"


NODE = NodeType(
    "list.numbered",
    "2d",
    inputs={"list": "list"},
    outputs={"image": ("image", "image")},
    title="Number a list's pictures",
    marks="processed",
)
