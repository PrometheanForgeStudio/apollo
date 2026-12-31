"""Videos one after another: the `video.join` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "video.join"


NODE = NodeType(
    "video.join",
    "ffmpeg-video",
    inputs={f"video_{n}": "video" for n in range(1, 5)},
    optional_inputs=("video_3", "video_4"),
    outputs={"video": ("video", "video")},
    params={"width": int, "height": int, "fps": float, "cuts": str},
    defaults={"width": 1280, "height": 720, "fps": 24.0, "cuts": ""},
    lines=("cuts",),
    limits={"width": (16, 4096), "height": (16, 4096), "fps": (1.0, 60.0)},
    title="Join videos",
    marks="processed",
    timeout_s=1800,
)
