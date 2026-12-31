"""A mouth moves to speech: the `video.lipsync` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "video.lipsync"


NODE = NodeType(
    "video.lipsync",
    "musetalk",
    inputs={"audio": "audio", "video": "video", "image": "image"},
    optional_inputs=("video", "image"),
    outputs={"video": ("video", "video")},
    title="Lipsync",
    marks="generated",
    timeout_s=7200,
)
