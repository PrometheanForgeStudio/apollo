"""Check the sprites: the `check.sprites` node."""

from __future__ import annotations

from muse.pipelines.steps.validate_sprites import validate_sprites
from hephaestus.workflow.node_type import NodeType


TYPE = "check.sprites"


NODE = NodeType(
    inputs={"report": "sprite-report"},
    outputs={"report": ("sprite-check", "report")},
    params={"colours": int, "transparent": bool},
    defaults={"colours": None, "transparent": True},
    title="Check the sprites",
    marks="validated",
    builtin=validate_sprites,
    slot="check",
)
