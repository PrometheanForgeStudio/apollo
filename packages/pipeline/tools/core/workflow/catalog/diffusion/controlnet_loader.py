"""ComfyUI's `ControlNetLoader`: the `diffusion.controlnet-loader` node."""

from __future__ import annotations

from tools.core import diffusion
from tools.core.workflow.node_type import NodeType


TYPE = "diffusion.controlnet-loader"


def _configure(nid: str, values: dict, inputs: dict, params: dict, title: str) -> tuple:
    return {**values, **diffusion.controlnet(str(values.get("control_net_name") or ""))}, title, None


def _offers() -> dict:
    found = diffusion.controlnets()
    return {"control_net_name": found} if found else {}


NODE = NodeType(
    "diffusion.run",
    "diffusers",
    outputs={"control_net": ("CONTROL_NET", "control_net")},
    params={"control_net_name": str},
    required=("control_net_name",),
    title="ControlNetLoader",
    pack="diffusion",
    worker="control.ControlNetLoader",
    configure=_configure,
    offers=_offers,
)
