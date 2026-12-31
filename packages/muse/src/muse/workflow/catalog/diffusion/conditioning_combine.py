"""ComfyUI's `ConditioningCombine`: the `diffusion.conditioning-combine` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "diffusion.conditioning-combine"


NODE = NodeType(
    "diffusion.run",
    "diffusers",
    inputs={"conditioning_1": "CONDITIONING", "conditioning_2": "CONDITIONING"},
    outputs={"conditioning": ("CONDITIONING", "conditioning")},
    title="ConditioningCombine",
    pack="diffusion",
    worker="text.ConditioningCombine",
)
