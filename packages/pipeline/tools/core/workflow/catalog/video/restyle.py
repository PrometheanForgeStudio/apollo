"""A video drawn again from a description: the `video.restyle` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "video.restyle"


NODE = NodeType(
    "video.restyle",
    "wan-video",
    inputs={"video": "video"},
    outputs={"video": ("video", "video")},
    params={"prompt": str, "strength": float, "width": int, "height": int, "frames": int, "steps": int, "seed": int},
    defaults={"strength": 0.7, "width": 832, "height": 480, "frames": 49, "steps": 30, "seed": 0},
    limits={"strength": (0.1, 1.0), "width": (256, 1280), "height": (256, 1280), "frames": (5, 81), "steps": (1, 60)},
    required=("prompt",),
    lines=("prompt",),
    title="Draw a video again",
    marks="generated",
    timeout_s=14400,
)
