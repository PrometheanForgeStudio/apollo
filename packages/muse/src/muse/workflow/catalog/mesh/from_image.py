"""Make the mesh: the `mesh.from-image` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "mesh.from-image"


NODE = NodeType(
    "mesh.generate.from-image",
    "pixal3d",
    inputs={"image": "image"},
    outputs={
        "mesh": ("mesh", "mesh"),
        "raw": ("mesh", "raw"),
        "cameras": ("json", "cameras"),
        "picture": ("image", "picture"),
    },
    params={"seed": int},
    title="Make the mesh",
    marks="generated",
)
