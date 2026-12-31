"""Add detail to a mesh from its picture: the `mesh.refine` node."""

from __future__ import annotations

from tools.core.workflow.catalog.shared import SEEDED
from tools.core.workflow.node_type import NodeType


TYPE = "mesh.refine"


NODE = NodeType(
    "mesh.refine.from-image",
    "direct3d",
    inputs={"image": "image", "mesh": "mesh", "original": "image"},
    optional_inputs=("original",),
    outputs={"mesh": ("mesh", "mesh")},
    params={**SEEDED, "resolution": str, "target_faces": int, "texture": bool},
    defaults={"resolution": "1024", "target_faces": 500000, "texture": False},
    choices={"resolution": ("512", "1024", "1536")},
    title="Add detail from a picture",
    marks="generated",
    timeout_s=7200,
)
