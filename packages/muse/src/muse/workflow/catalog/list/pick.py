"""Some pictures of a list by number: the `list.pick` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "list.pick"


NODE = NodeType(
    "list.pick",
    "2d",
    inputs={"list": "list"},
    outputs={"list": ("list", "list")},
    params={"numbers": str},
    defaults={"numbers": ""},
    lines=("numbers",),
    title="Pick from a list",
    marks="processed",
)
