"""ComfyUI's `VAEDecode`: the `diffusion.vae-decode` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "diffusion.vae-decode"


NODE = NodeType(
    "diffusion.run",
    "diffusers",
    inputs={"samples": "LATENT", "vae": "VAE"},
    outputs={"image": ("image", "image")},
    title="VAEDecode",
    pack="diffusion",
    worker="vae.VAEDecode",
)
