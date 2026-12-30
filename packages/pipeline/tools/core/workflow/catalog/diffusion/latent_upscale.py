"""ComfyUI's `LatentUpscale`: the `diffusion.latent-upscale` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "diffusion.latent-upscale"


NODE = NodeType(
    "diffusion.run",
    "diffusers",
    inputs={"samples": "LATENT"},
    outputs={"latent": ("LATENT", "latent")},
    params={"upscale_method": str, "width": int, "height": int, "crop": str},
    defaults={"upscale_method": "nearest-exact", "width": 512, "height": 512, "crop": "disabled"},
    limits={"width": (0, 4096), "height": (0, 4096)},
    choices={"upscale_method": ("nearest-exact", "bilinear", "area", "bicubic"), "crop": ("disabled", "center")},
    title="LatentUpscale",
    pack="diffusion",
    worker="latent.LatentUpscale",
)
