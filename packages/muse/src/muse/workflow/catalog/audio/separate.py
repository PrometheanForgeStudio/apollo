"""Take a song apart: the `audio.separate` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "audio.separate"


NODE = NodeType(
    "audio.separate",
    "demucs",
    inputs={"audio": "audio"},
    outputs={name: ("audio", name) for name in ("vocals", "instrumental", "drums", "bass", "other")},
    title="Separate voice and music",
    marks="processed",
    timeout_s=3600,
)
