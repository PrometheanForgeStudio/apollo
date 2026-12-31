"""ComfyUI's `EmptyLatentImage`: the `diffusion.empty-latent-image` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "diffusion.empty-latent-image"


NODE = NodeType(
    "diffusion.run",
    "diffusers",
    outputs={"latent": ("LATENT", "latent")},
    params={"width": int, "height": int},
    defaults={"width": 1024, "height": 1024},
    limits={"width": (16, 4096), "height": (16, 4096)},
    title="EmptyLatentImage",
    pack="diffusion",
    worker="latent.EmptyLatentImage",
)
