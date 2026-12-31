"""A recording said again in another recording's voice: the `audio.change-voice` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "audio.change-voice"


NODE = NodeType(
    "audio.change-voice",
    "seed-vc",
    inputs={"audio": "audio", "voice": "audio"},
    outputs={"audio": ("audio", "audio")},
    params={"seed": int},
    defaults={"seed": 0},
    title="Change the voice",
    marks="generated",
    timeout_s=3600,
)
