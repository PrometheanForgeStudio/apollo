"""ComfyUI's `ImageUpscaleWithModel`: the `diffusion.image-upscale-with-model` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "diffusion.image-upscale-with-model"


NODE = NodeType(
    "diffusion.run",
    "diffusers",
    inputs={"upscale_model": "UPSCALE_MODEL", "image": "image"},
    outputs={"image": ("image", "image")},
    title="ImageUpscaleWithModel",
    pack="diffusion",
    worker="upscale.ImageUpscaleWithModel",
)
