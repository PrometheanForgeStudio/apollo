"""Make the mesh: the `mesh.addon` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "mesh.addon"


NODE = NodeType(
    "mesh.generate.addon",
    "addon",
    outputs={"mesh": ("mesh", "mesh")},
    params={"addon": str, "tool": str, "inputs": str, "seed": int, "seed_offset": int},
    defaults={"inputs": ""},
    required=("addon", "tool"),
    title="Make the mesh",
    marks="generated",
    lines=("inputs",),
)
