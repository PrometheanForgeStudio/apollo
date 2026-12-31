"""Make a coarse mesh for Direct3D-V3: the `mesh.coarse` node."""

from __future__ import annotations

from tools.core.workflow.catalog.shared import SEEDED
from tools.core.workflow.node_type import NodeType


TYPE = "mesh.coarse"


NODE = NodeType(
    "mesh.generate.coarse",
    "vecshape",
    inputs={"image": "image"},
    outputs={"mesh": ("mesh", "mesh")},
    params=SEEDED,
    title="Make a coarse mesh (VecShape)",
    marks="generated",
    timeout_s=3600,
)
