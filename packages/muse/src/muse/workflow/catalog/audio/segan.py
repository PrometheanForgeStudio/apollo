"""Synthesise a sound from a SEGAN source: the `audio.segan` node."""

from __future__ import annotations

from hephaestus.storage import slug
from hephaestus.workflow.node_type import NodeType


TYPE = "audio.segan"


def configure(nid, values, inputs, params, title):
    values.setdefault("name", slug(params.get("name") or "sound").replace("-", "_"))
    return values, title, None


NODE = NodeType(
    "audio.compile.from-text",
    "segan",
    outputs={"audio": ("audio", "audio")},
    params={"source": str, "name": str, "type": str, "style": str},
    defaults={"type": "sfx", "style": None},
    required=("source",),
    title="Synthesise a sound",
    marks="generated",
    lines=("source",),
    choices={"type": ("sfx", "song")},
    configure=configure,
)
