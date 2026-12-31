"""ComfyUI's `VAEEncodeForInpaint`: the `diffusion.vae-encode-for-inpaint` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "diffusion.vae-encode-for-inpaint"


NODE = NodeType(
    "diffusion.run",
    "diffusers",
    inputs={"pixels": "image", "vae": "VAE", "mask": "mask"},
    outputs={"latent": ("LATENT", "latent")},
    params={"grow_mask_by": int},
    defaults={"grow_mask_by": 6},
    limits={"grow_mask_by": (0, 64)},
    title="VAEEncodeForInpaint",
    pack="diffusion",
    worker="mask.VAEEncodeForInpaint",
)
