"""Compile pixel art from a PAGAN source: the `image.pagan` node."""

from __future__ import annotations

from tools.core.storage import slug
from tools.core.workflow.node_type import NodeType


TYPE = "image.pagan"


def configure(nid, values, inputs, params, title):
    values.setdefault("name", slug(params.get("name") or "sprite").replace("-", "_"))
    return values, title, None


NODE = NodeType(
    "image.compile.from-text",
    "pagan",
    outputs={"image": ("image", "image")},
    params={"source": str, "name": str, "type": str, "perspective": str},
    defaults={"type": "sprite", "perspective": None},
    required=("source",),
    title="Compile pixel art",
    marks="generated",
    lines=("source",),
    choices={"type": ("sprite", "model")},
    configure=configure,
)
