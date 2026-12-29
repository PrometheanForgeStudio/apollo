"""Make the mesh: the `mesh.from-views` node."""

from __future__ import annotations

from tools.core.workflow.catalog.shared import SEEDED
from tools.core.workflow.node_type import NodeType


TYPE = "mesh.from-views"


NODE = NodeType(
    "mesh.generate.from-views",
    "pixal3d",
    inputs={"image": "image", "back": "image", "right": "image", "left": "image"},
    optional_inputs=("right", "left"),
    outputs={
        "mesh": ("mesh", "mesh"),
        "raw": ("mesh", "raw"),
        "cameras": ("json", "cameras"),
        "picture": ("image", "picture"),
        "picture_back": ("image", "picture_back"),
    },
    params=SEEDED,
    title="Make the mesh",
    marks="generated",
)
