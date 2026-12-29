"""Walk and idle cycles: the `rig.animate-quadruped` node."""

from __future__ import annotations

from tools.core.workflow.catalog.shared import RIGGED
from tools.core.workflow.node_type import NodeType


TYPE = "rig.animate-quadruped"


NODE = NodeType(
    "mesh.animate.quadruped",
    "kiln-quadruped",
    inputs={"mesh": "mesh"},
    outputs=RIGGED,
    params={"motions": str, "period": int, "stride": float, "crouch": float, "lid_blink": str},
    defaults={"motions": "walk,idle"},
    title="Walk and idle cycles",
    marks="processed",
    timeout_s=1800,
)
