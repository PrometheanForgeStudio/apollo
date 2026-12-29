"""Paint the saved shape: the `mesh.repaint` node."""

from __future__ import annotations

from tools.core.workflow.catalog.shared import SEEDED
from tools.core.workflow.node_type import NodeType


TYPE = "mesh.repaint"


NODE = NodeType(
    "mesh.repaint.shape",
    "pixal3d",
    inputs={
        "image": "image",
        "back": "image",
        "original": "image",
        "original_back": "image",
        "shape": "shape",
        "shape_info": "report",
    },
    optional_inputs=("back", "original_back"),
    outputs={
        "mesh": ("mesh", "mesh"),
        "raw": ("mesh", "raw"),
        "cameras": ("json", "cameras"),
        "picture": ("image", "picture"),
        "picture_back": ("image", "picture_back"),
    },
    params=SEEDED,
    title="Paint the saved shape",
    marks="generated",
)
