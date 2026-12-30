"""Turn the front toward an axis: the `mesh.face` node."""

from __future__ import annotations

from tools.core.workflow.catalog.shared import RIGGED
from tools.core.workflow.node_type import NodeType


TYPE = "mesh.face"


NODE = NodeType(
    "mesh.face",
    "blender-mesh-tools",
    inputs={"mesh": "mesh"},
    outputs=RIGGED,
    params={"axis": str},
    defaults={"axis": "+z"},
    choices={"axis": ("+z", "-z", "+x", "-x", "+y", "-y")},
    title="Turn the front toward an axis",
    marks="processed",
    timeout_s=900,
)
