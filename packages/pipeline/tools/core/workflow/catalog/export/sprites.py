"""Package the sprites: the `export.sprites` node."""

from __future__ import annotations

from tools.core.pipelines.steps.package_sprites import package_sprites
from tools.core.workflow.node_type import NodeType


TYPE = "export.sprites"


NODE = NodeType(
    inputs={"report": "sprite-check", "atlas": "image"},
    title="Package the sprites",
    marks="exported",
    builtin=package_sprites,
    gates=("none", "before"),
    slot="export",
)
