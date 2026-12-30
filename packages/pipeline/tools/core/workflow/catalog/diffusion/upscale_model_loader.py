"""ComfyUI's `UpscaleModelLoader`: the `diffusion.upscale-model-loader` node."""

from __future__ import annotations

from tools.core import diffusion
from tools.core.workflow.node_type import NodeType


TYPE = "diffusion.upscale-model-loader"


def _configure(nid: str, values: dict, inputs: dict, params: dict, title: str) -> tuple:
    return {**values, **diffusion.upscaler(str(values.get("model_name") or ""))}, title, None


def _offers() -> dict:
    found = tuple(diffusion.upscalers())
    return {"model_name": found} if found else {}


NODE = NodeType(
    "diffusion.run",
    "diffusers",
    outputs={"upscale_model": ("UPSCALE_MODEL", "upscale_model")},
    params={"model_name": str},
    required=("model_name",),
    title="UpscaleModelLoader",
    pack="diffusion",
    worker="upscale.UpscaleModelLoader",
    configure=_configure,
    offers=_offers,
)
