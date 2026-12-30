"""Cut, fade and join sounds: the `audio.edit` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "audio.edit"


NODE = NodeType(
    "audio.edit",
    "ffmpeg-audio",
    inputs={"audio": "audio"},
    # Sounds that follow the first one, in the order of their numbers.
    many={"audio_": ("audio", "[2-8]")},
    optional_many=True,
    outputs={"audio": ("audio", "audio")},
    # The cut and the fades are in seconds; an end of 0 runs to the end.
    params={"start_s": float, "end_s": float, "fade_in_s": float, "fade_out_s": float},
    defaults={"start_s": 0.0, "end_s": 0.0, "fade_in_s": 0.0, "fade_out_s": 0.0},
    limits={name: (0, 3600) for name in ("start_s", "end_s", "fade_in_s", "fade_out_s")},
    title="Cut, fade and join",
    marks="processed",
    timeout_s=900,
)
