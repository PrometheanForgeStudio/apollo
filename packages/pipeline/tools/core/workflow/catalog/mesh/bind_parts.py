"""Fold loose parts into the skin: the `mesh.bind-parts` node."""

from __future__ import annotations

from tools.core.pipelines.steps.bind_parts import bind_parts
from tools.core.workflow.node_type import NodeType


TYPE = "mesh.bind-parts"


NODE = NodeType(
    inputs={"mesh": "mesh"},
    outputs={"mesh": ("mesh", "mesh")},
    title="Fold loose parts into the skin",
    marks="processed",
    builtin=bind_parts,
)
