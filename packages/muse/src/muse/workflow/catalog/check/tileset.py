"""Check the tiles: the `check.tileset` node."""

from __future__ import annotations

from muse.surface_pipelines import check_tiles
from hephaestus.workflow.node_type import NodeType


TYPE = "check.tileset"


NODE = NodeType(
    inputs={"layout": "tileset"},
    outputs={"report": ("surface-check", "report")},
    title="Check the tiles",
    marks="validated",
    builtin=check_tiles,
    slot="check",
)
