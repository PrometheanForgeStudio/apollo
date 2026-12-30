"""ComfyUI's `LoraLoaderModelOnly`: the `diffusion.lora-loader-model-only` node."""

from __future__ import annotations

from tools.core import diffusion
from tools.core.workflow.node_type import NodeType


TYPE = "diffusion.lora-loader-model-only"


def _configure(nid: str, values: dict, inputs: dict, params: dict, title: str) -> tuple:
    return {**values, **diffusion.lora(str(values.get("lora_name") or ""))}, title, None


def _offers() -> dict:
    found = diffusion.loras()
    return {"lora_name": found} if found else {}


NODE = NodeType(
    "diffusion.run",
    "diffusers",
    inputs={"model": "MODEL"},
    outputs={"model": ("MODEL", "model")},
    params={"lora_name": str, "strength_model": float},
    defaults={"strength_model": 1.0},
    limits={"strength_model": (-100, 100)},
    required=("lora_name",),
    title="LoraLoaderModelOnly",
    pack="diffusion",
    worker="lora.LoraLoaderModelOnly",
    configure=_configure,
    offers=_offers,
)
