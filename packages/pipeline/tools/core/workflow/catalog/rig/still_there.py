"""Bones and motions are still there: the `rig.still-there` node."""

from __future__ import annotations

from tools.core.pipelines.steps.change import keep_rig
from tools.core.workflow.node_type import NodeType


TYPE = "rig.still-there"


NODE = NodeType(
    inputs={"before": "mesh", "after": "mesh"},
    title="Bones and motions are still there",
    builtin=keep_rig,
)
