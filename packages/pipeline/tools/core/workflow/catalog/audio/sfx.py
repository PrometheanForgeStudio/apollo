"""Make the sound: the `audio.sfx` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "audio.sfx"


NODE = NodeType(
    "audio.generate.sfx",
    "moss-sfx",
    outputs={"audio": ("audio", "audio")},
    params={"prompt": str, "seconds": float, "steps": int, "seed": int, "seed_offset": int},
    defaults={"seconds": 5.0, "steps": 100},
    required=("prompt",),
    title="Make the sound",
    marks="generated",
    timeout_s=3600,
    lines=("prompt",),
)
