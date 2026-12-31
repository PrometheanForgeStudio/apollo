"""Make the mesh: the `mesh.kiln` node."""

from __future__ import annotations

from hephaestus.storage import slug
from hephaestus.workflow.node_type import NodeType


TYPE = "mesh.kiln"


def configure(nid, values, inputs, params, title):
    values.setdefault("name", slug(params.get("name") or "prop").replace("-", "_"))
    return values, title, None


NODE = NodeType(
    "mesh.compile.from-text",
    "kiln3d",
    outputs={"mesh": ("mesh", "mesh")},
    params={"name": str, "template": str, "style": str, "source": str, "seed": int, "seed_offset": int},
    defaults={"template": "bean", "style": None},
    title="Make the mesh",
    marks="generated",
    configure=configure,
)
