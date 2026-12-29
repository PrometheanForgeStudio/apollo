"""Package the audio: the `export.audio` node."""

from __future__ import annotations

from tools.core.audio_pipelines import package_audio
from tools.core.workflow.node_type import NodeType


TYPE = "export.audio"


NODE = NodeType(
    inputs={"report": "audio-check"},
    title="Package the audio",
    marks="exported",
    builtin=package_audio,
    gates=("none", "before"),
    slot="export",
)
