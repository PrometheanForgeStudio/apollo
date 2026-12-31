"""Follow one thing through a video: the `video.track` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "video.track"


NODE = NodeType(
    "video.track",
    "sam-track",
    inputs={"video": "video"},
    outputs={"mask": ("video", "mask"), "cut": ("video", "cut"), "report": ("report", "report")},
    params={"point": str, "time": float, "fps": float},
    defaults={"point": "0.5,0.5", "time": 0.0, "fps": 12.0},
    limits={"fps": (1.0, 30.0)},
    lines=("point",),
    title="Track something in a video",
    marks="processed",
    timeout_s=3600,
)
