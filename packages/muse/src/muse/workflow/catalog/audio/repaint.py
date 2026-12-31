"""Part of a piece of music made again from a description: the `audio.repaint` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "audio.repaint"


NODE = NodeType(
    "audio.repaint",
    "ace-step-repaint",
    inputs={"audio": "audio"},
    outputs={"audio": ("audio", "audio")},
    params={"prompt": str, "lyrics": str, "start": float, "end": float, "seed": int},
    defaults={"start": 0.0, "end": -1.0, "seed": 1},
    limits={"start": (0.0, 600.0), "end": (-1.0, 600.0)},
    required=("prompt",),
    lines=("prompt", "lyrics"),
    title="Repaint part of the music",
    marks="generated",
    timeout_s=3600,
)
