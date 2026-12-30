"""ComfyUI's `SetLatentNoiseMask`: the `diffusion.set-latent-noise-mask` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "diffusion.set-latent-noise-mask"


NODE = NodeType(
    "diffusion.run",
    "diffusers",
    inputs={"samples": "LATENT", "mask": "mask"},
    outputs={"latent": ("LATENT", "latent")},
    title="SetLatentNoiseMask",
    pack="diffusion",
    worker="mask.SetLatentNoiseMask",
)
