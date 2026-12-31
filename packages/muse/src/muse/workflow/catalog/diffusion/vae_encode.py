"""ComfyUI's `VAEEncode`: the `diffusion.vae-encode` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "diffusion.vae-encode"


NODE = NodeType(
    "diffusion.run",
    "diffusers",
    inputs={"pixels": "image", "vae": "VAE"},
    outputs={"latent": ("LATENT", "latent")},
    title="VAEEncode",
    pack="diffusion",
    worker="vae.VAEEncode",
)
