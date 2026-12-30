"""Stand it upright: the `mesh.level` node."""

from __future__ import annotations

from tools.core.workflow.catalog.shared import RIGGED
from tools.core.workflow.node_type import NodeType


TYPE = "mesh.level"


NODE = NodeType(
    "mesh.level",
    "blender-mesh-tools",
    inputs={"mesh": "mesh"},
    outputs=RIGGED,
    title="Stand it upright",
    marks="processed",
    timeout_s=900,
)
