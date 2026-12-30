"""ComfyUI's `LoraLoader`: the `diffusion.lora-loader` node."""

from __future__ import annotations

from tools.core import diffusion
from tools.core.workflow.node_type import NodeType


TYPE = "diffusion.lora-loader"


def _configure(nid: str, values: dict, inputs: dict, params: dict, title: str) -> tuple:
    return {**values, **diffusion.lora(str(values.get("lora_name") or ""))}, title, None


def _offers() -> dict:
    found = diffusion.loras()
    return {"lora_name": found} if found else {}


NODE = NodeType(
    "diffusion.run",
    "diffusers",
    inputs={"model": "MODEL", "clip": "CLIP"},
    outputs={"model": ("MODEL", "model"), "clip": ("CLIP", "clip")},
    params={"lora_name": str, "strength_model": float, "strength_clip": float},
    defaults={"strength_model": 1.0, "strength_clip": 1.0},
    limits={"strength_model": (-100, 100), "strength_clip": (-100, 100)},
    required=("lora_name",),
    title="LoraLoader",
    pack="diffusion",
    worker="lora.LoraLoader",
    configure=_configure,
    offers=_offers,
)
