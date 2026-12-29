"""Add the finishes: the `mesh.finishes` node."""

from __future__ import annotations

from tools.core.pipelines.steps.copy_model import finish_model
from tools.core.workflow.node_type import NodeType


TYPE = "mesh.finishes"


NODE = NodeType(
    inputs={"mesh": "mesh"},
    outputs={"mesh": ("mesh", "mesh")},
    params={"finishes": str},
    required=("finishes",),
    title="Add the finishes",
    marks="processed",
    builtin=finish_model,
    lines=("finishes",),
)
