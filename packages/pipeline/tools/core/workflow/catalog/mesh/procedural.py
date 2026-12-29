"""Make the mesh: the `mesh.procedural` node."""

from __future__ import annotations

from tools.core.providers.blender import RECIPES
from tools.core.storage import slug
from tools.core.workflow.catalog.shared import RIGGED
from tools.core.workflow.node_type import NodeType


TYPE = "mesh.procedural"


def configure(nid, values, inputs, params, title):
    values.setdefault("name", slug(params.get("name") or "prop").replace("-", "_"))
    return values, title, None


NODE = NodeType(
    "mesh.generate.procedural",
    "blender-procedural",
    outputs=RIGGED,
    params={"recipe": str, "seed": int, "height_m": float, "name": str},
    defaults={"recipe": "crate", "height_m": 1.0},
    title="Make the mesh",
    marks="generated",
    choices={"recipe": RECIPES},
    configure=configure,
)
