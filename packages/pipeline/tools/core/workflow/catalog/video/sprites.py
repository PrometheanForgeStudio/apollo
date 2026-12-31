"""Sprite frames and a sheet out of a video: the `video.sprites` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "video.sprites"


NODE = NodeType(
    "video.sprites",
    "ffmpeg-video",
    inputs={"video": "video"},
    outputs={"sheet": ("image", "sheet"), "list": ("list", "list")},
    params={"fps": float, "start": float, "end": float, "size": int, "columns": int, "background": str, "tolerance": int},
    defaults={"fps": 8.0, "start": 0.0, "end": -1.0, "size": 256, "columns": 0, "background": "flat", "tolerance": 32},
    choices={"background": ("flat", "model", "keep")},
    limits={"size": (16, 1024), "columns": (0, 16), "tolerance": (0, 255), "fps": (0.1, 30.0)},
    title="Sprites from a video",
    marks="processed",
    timeout_s=3600,
)
