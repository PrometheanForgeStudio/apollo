"""Motion from the description: the `rig.animate-text` node."""

from __future__ import annotations

from tools.core.workflow.catalog.shared import RIGGED
from tools.core.workflow.node_type import NodeType


TYPE = "rig.animate-text"


NODE = NodeType(
    "mesh.animate.text",
    "unimate",
    inputs={"mesh": "mesh"},
    outputs=RIGGED,
    params={
        "prompts": str,
        "reps": int,
        "take": int,
        "seed": int,
        "cfg": float,
        "loop": str,
        "annotation": str,
        "force": str,
    },
    defaults={"reps": 4, "take": 1, "loop": "yes", "annotation": "", "force": "no"},
    required=("prompts",),
    title="Motion from the description",
    marks="generated",
    timeout_s=7200,
    lines=("prompts", "annotation"),
)
