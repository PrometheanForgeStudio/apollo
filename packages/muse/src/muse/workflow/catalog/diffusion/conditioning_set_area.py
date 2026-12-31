"""ComfyUI's `ConditioningSetArea`: the `diffusion.conditioning-set-area` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "diffusion.conditioning-set-area"


NODE = NodeType(
    "diffusion.run",
    "diffusers",
    inputs={"conditioning": "CONDITIONING"},
    outputs={"conditioning": ("CONDITIONING", "conditioning")},
    params={"width": int, "height": int, "x": int, "y": int, "strength": float},
    defaults={"width": 64, "height": 64, "x": 0, "y": 0, "strength": 1.0},
    limits={"width": (64, 4096), "height": (64, 4096), "x": (0, 4096), "y": (0, 4096), "strength": (0, 10)},
    title="ConditioningSetArea",
    pack="diffusion",
    worker="text.ConditioningSetArea",
)
