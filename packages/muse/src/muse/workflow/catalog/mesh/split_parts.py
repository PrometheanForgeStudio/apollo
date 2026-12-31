"""A model cut into the parts it looks made of: the `mesh.split-parts` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "mesh.split-parts"


NODE = NodeType(
    "mesh.split-parts",
    "sam-parts",
    inputs={"mesh": "mesh"},
    outputs={"mesh": ("mesh", "mesh"), "report": ("report", "report")},
    params={"parts": int},
    defaults={"parts": 8},
    limits={"parts": (2, 64)},
    title="Split into parts",
    marks="processed",
    timeout_s=3600,
    preview=True,
)
