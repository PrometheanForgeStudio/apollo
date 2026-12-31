"""Spot fix: the `mesh.fix-spot` node."""

from __future__ import annotations

from muse.workflow.catalog.shared import RIGGED
from hephaestus.workflow.node_type import NodeType


TYPE = "mesh.fix-spot"


NODE = NodeType(
    "mesh.patch-spot",
    "spot-fix",
    inputs={"mesh": "mesh", "report": "report", "views": "views"},
    outputs=RIGGED,
    params={"spots": str},
    required=("spots",),
    title="Spot fix",
    marks="processed",
    timeout_s=1800,
)
