"""Make the sound: the `audio.sfx-preset` node."""

from __future__ import annotations

from tools.core.providers.sfx_synth import PRESETS
from tools.core.workflow.node_type import NodeType


TYPE = "audio.sfx-preset"


NODE = NodeType(
    "audio.generate.sfx",
    "sfx-synth",
    outputs={"audio": ("audio", "audio")},
    params={"preset": str, "seed": int, "seed_offset": int},
    defaults={"preset": "click"},
    title="Make the sound",
    marks="generated",
    timeout_s=3600,
    choices={"preset": PRESETS},
)
