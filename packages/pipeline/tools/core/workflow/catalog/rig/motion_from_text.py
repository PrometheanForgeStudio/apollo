"""A movement described in words, as a motion: the `rig.motion-from-text` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "rig.motion-from-text"


NODE = NodeType(
    "motion.from-text",
    "kimodo",
    outputs={"motion": ("motion", "motion")},
    params={"prompt": str, "seconds": float, "seed": int},
    defaults={"seconds": 4.0, "seed": 1},
    limits={"seconds": (1.0, 10.0)},
    required=("prompt",),
    lines=("prompt",),
    title="Make a motion from words",
    marks="generated",
    timeout_s=1800,
)
