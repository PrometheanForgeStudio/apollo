"""ComfyUI's `ConditioningZeroOut`: the `diffusion.conditioning-zero-out` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "diffusion.conditioning-zero-out"


NODE = NodeType(
    "diffusion.run",
    "diffusers",
    inputs={"conditioning": "CONDITIONING"},
    outputs={"conditioning": ("CONDITIONING", "conditioning")},
    title="ConditioningZeroOut",
    pack="diffusion",
    worker="text.ConditioningZeroOut",
)
