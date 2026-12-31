"""ComfyUI's `LatentUpscaleBy`: the `diffusion.latent-upscale-by` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "diffusion.latent-upscale-by"


NODE = NodeType(
    "diffusion.run",
    "diffusers",
    inputs={"samples": "LATENT"},
    outputs={"latent": ("LATENT", "latent")},
    params={"upscale_method": str, "scale_by": float},
    defaults={"upscale_method": "nearest-exact", "scale_by": 1.5},
    limits={"scale_by": (0.01, 8)},
    choices={"upscale_method": ("nearest-exact", "bilinear", "area", "bicubic")},
    title="LatentUpscaleBy",
    pack="diffusion",
    worker="latent.LatentUpscaleBy",
)
