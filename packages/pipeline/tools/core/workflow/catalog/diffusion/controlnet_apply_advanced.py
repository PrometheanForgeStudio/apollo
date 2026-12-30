"""ComfyUI's `ControlNetApplyAdvanced`: the `diffusion.controlnet-apply-advanced` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "diffusion.controlnet-apply-advanced"


NODE = NodeType(
    "diffusion.run",
    "diffusers",
    inputs={"positive": "CONDITIONING", "negative": "CONDITIONING", "control_net": "CONTROL_NET", "image": "image"},
    outputs={"positive": ("CONDITIONING", "positive"), "negative": ("CONDITIONING", "negative")},
    params={"strength": float, "start_percent": float, "end_percent": float},
    defaults={"strength": 1.0, "start_percent": 0.0, "end_percent": 1.0},
    limits={"strength": (0, 10), "start_percent": (0, 1), "end_percent": (0, 1)},
    title="ControlNetApplyAdvanced",
    pack="diffusion",
    worker="control.ControlNetApplyAdvanced",
)
