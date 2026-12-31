"""Say a text in a recording's voice: the `audio.clone` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "audio.clone"


NODE = NodeType(
    "audio.clone",
    "chatterbox",
    inputs={"audio": "audio"},
    outputs={"audio": ("audio", "audio")},
    params={"text": str},
    required=("text",),
    lines=("text",),
    title="Say it in this voice",
    marks="generated",
    timeout_s=3600,
)
