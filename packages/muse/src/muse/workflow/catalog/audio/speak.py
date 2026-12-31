"""Say a text in a preset voice: the `audio.speak` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "audio.speak"


NODE = NodeType(
    "audio.speak",
    "kokoro",
    outputs={"audio": ("audio", "audio")},
    params={"text": str, "voice": str, "speed": float},
    defaults={"voice": "af_heart", "speed": 1.0},
    required=("text",),
    choices={"voice": ('af_heart', 'af_bella', 'af_nicole', 'af_sarah', 'af_sky', 'am_adam', 'am_michael', 'am_puck', 'bf_emma', 'bf_isabella', 'bm_george', 'bm_lewis')},
    limits={"speed": (0.5, 2.0)},
    # A line written "am_michael: Hello" is said by that voice, so a dialogue is several lines.
    lines=("text",),
    title="Say it",
    marks="generated",
    timeout_s=3600,
)
