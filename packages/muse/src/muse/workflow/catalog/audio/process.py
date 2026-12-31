"""Trim and set the loudness: the `audio.process` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "audio.process"


NODE = NodeType(
    "audio.process",
    "ffmpeg-audio",
    inputs={"audio": "audio"},
    outputs={"audio": ("audio", "audio"), "ogg": ("audio", "ogg"), "report": ("report", "report")},
    params={
        "trim": bool,
        "one_shot": bool,
        "loop": bool,
        "composed": bool,
        "bpm": int,
        "loop_seconds": float,
        "target_lufs": float,
    },
    defaults={"trim": True},
    title="Trim and set the loudness",
    marks="processed",
    timeout_s=900,
)
