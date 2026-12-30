"""Set the origin: the `mesh.origin` node."""

from __future__ import annotations

from tools.core.workflow.catalog.shared import RIGGED
from tools.core.workflow.node_type import NodeType


TYPE = "mesh.origin"


NODE = NodeType(
    "mesh.origin",
    "blender-mesh-tools",
    inputs={"mesh": "mesh"},
    outputs=RIGGED,
    params={"x": str, "y": str, "z": str},
    defaults={"x": "center", "y": "min", "z": "center"},
    choices={a: ("min", "center", "max", "mass", "footprint") for a in ("x", "y", "z")},
    title="Set the origin",
    marks="processed",
    timeout_s=900,
)
