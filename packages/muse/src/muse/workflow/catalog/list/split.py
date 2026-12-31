"""Take pictures out of a list again: the `list.split` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "list.split"


NODE = NodeType(
    "list.split",
    "2d",
    inputs={"list": "list"},
    # A list with fewer pictures than this leaves the later ones empty.
    outputs={f"item_{n}": ("*", f"item_{n}") for n in range(1, 9)},
    params={"start": int},
    defaults={"start": 1},
    limits={"start": (1, 256)},
    title="Break a list",
    marks="processed",
)
