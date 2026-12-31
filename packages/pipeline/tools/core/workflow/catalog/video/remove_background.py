"""Cut the background out of a video: the `video.remove-background` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "video.remove-background"


NODE = NodeType(
    "video.remove-background",
    "ffmpeg-video",
    inputs={"video": "video"},
    outputs={"video": ("video", "video")},
    params={"background": str, "colour": str, "tolerance": int, "fps": float, "start": float, "end": float},
    defaults={"background": "flat", "colour": "", "tolerance": 32, "fps": 24.0, "start": 0.0, "end": -1.0},
    choices={"background": ("flat", "model")},
    limits={"tolerance": (0, 255), "fps": (1.0, 60.0)},
    title="Remove a video's background",
    marks="processed",
    timeout_s=3600,
)
