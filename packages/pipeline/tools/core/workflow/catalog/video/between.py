"""Draw between pictures: the `video.between` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "video.between"


NODE = NodeType(
    "video.between",
    "wan-video",
    inputs={"list": "list"},
    outputs={"video": ("video", "video")},
    params={"prompt": str, "width": int, "height": int, "frames": int, "steps": int, "seed": int},
    defaults={"width": 832, "height": 480, "frames": 49, "steps": 30, "seed": 0},
    limits={"width": (256, 1280), "height": (256, 1280), "frames": (5, 81), "steps": (1, 60)},
    required=("prompt",),
    lines=("prompt",),
    title="Draw between pictures",
    marks="generated",
    timeout_s=14400,
)
