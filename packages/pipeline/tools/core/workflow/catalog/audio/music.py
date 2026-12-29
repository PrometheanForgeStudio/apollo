"""Make the music: the `audio.music` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "audio.music"


NODE = NodeType(
    "audio.generate.music",
    "ace-step",
    outputs={"audio": ("audio", "audio")},
    params={
        "prompt": str,
        "lyrics": str,
        "duration": float,
        "seed": int,
        "bpm": int,
        "key": str,
        "planning": bool,
        "seed_offset": int,
    },
    defaults={"lyrics": "", "duration": 60.0, "bpm": None, "key": "", "planning": False},
    required=("prompt",),
    title="Make the music",
    marks="generated",
    timeout_s=3600,
    lines=("prompt", "lyrics"),
)
