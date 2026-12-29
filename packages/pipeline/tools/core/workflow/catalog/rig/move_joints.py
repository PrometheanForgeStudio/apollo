"""Move the joints: the `rig.move-joints` node."""

from __future__ import annotations

from tools.core.pipelines.steps.joints import move_joints
from tools.core.workflow.catalog.shared import RIGGED
from tools.core.workflow.node_type import NodeType


TYPE = "rig.move-joints"


NODE = NodeType(
    inputs={"mesh": "mesh", "report": "report"},
    outputs=RIGGED,
    params={"joints": str},
    required=("joints",),
    title="Move the joints",
    marks="processed",
    builtin=move_joints,
)
