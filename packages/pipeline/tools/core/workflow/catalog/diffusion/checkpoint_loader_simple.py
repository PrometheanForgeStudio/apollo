"""ComfyUI's `CheckpointLoaderSimple`: the `diffusion.checkpoint-loader-simple` node."""

from __future__ import annotations

from tools.core import diffusion
from tools.core.workflow.node_type import NodeType


TYPE = "diffusion.checkpoint-loader-simple"


def _configure(nid: str, values: dict, inputs: dict, params: dict, title: str) -> tuple:
    return {**values, **diffusion.checkpoint(str(values.get("ckpt_name") or ""))}, title, None


def _offers() -> dict:
    found = diffusion.checkpoints()
    return {"ckpt_name": found} if found else {}  # with none, the run says where to put one


NODE = NodeType(
    "diffusion.run",
    "diffusers",
    outputs={"model": ("MODEL", "model"), "clip": ("CLIP", "clip"), "vae": ("VAE", "vae")},
    params={"ckpt_name": str},
    required=("ckpt_name",),
    title="CheckpointLoaderSimple",
    pack="diffusion",
    worker="checkpoint.CheckpointLoaderSimple",
    configure=_configure,
    offers=_offers,
)
