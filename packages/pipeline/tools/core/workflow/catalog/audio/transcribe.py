"""Write down what is said: the `audio.transcribe` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "audio.transcribe"


NODE = NodeType(
    "audio.transcribe",
    "whisper",
    inputs={"audio": "audio"},
    outputs={"text": ("text", "text")},
    title="Write down what is said",
    marks="processed",
    timeout_s=3600,
)
