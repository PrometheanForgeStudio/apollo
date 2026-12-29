"""Play preset motions: the `rig.animate` node."""

from __future__ import annotations

from tools.core.workflow.catalog.shared import RIGGED
from tools.core.workflow.node_type import NodeType


TYPE = "rig.animate"


NODE = NodeType(
    "mesh.animate",
    "kiln-motions",
    inputs={"mesh": "mesh"},
    outputs=RIGGED,
    params={
        "motions": str,
        "speed": float,
        "take": str,
        "loop": str,
        "no_fix": str,
        "stiff_fingers": str,
        "calm": str,
        "blink": str,
    },
    defaults={
        "speed": 1.0,
        "take": "A",
        "loop": "yes",
        "no_fix": "",
        "stiff_fingers": "no",
        "calm": "no",
        "blink": "no",
    },
    required=("motions",),
    title="Play preset motions",
    marks="processed",
    timeout_s=1800,
)
