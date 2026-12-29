"""Check the audio: the `check.audio` node."""

from __future__ import annotations

from tools.core.audio_pipelines import validate_audio
from tools.core.workflow.catalog.shared import NUMBERED
from tools.core.workflow.node_type import NodeType


TYPE = "check.audio"


NODE = NodeType(
    outputs={"report": ("audio-check", "report")},
    params={"target_lufs": float, "one_shot": bool},
    defaults={"target_lufs": -24.0, "one_shot": False},
    title="Check the audio",
    marks="validated",
    builtin=validate_audio,
    many={"audio_": ("audio", NUMBERED)},
    slot="check",
)
