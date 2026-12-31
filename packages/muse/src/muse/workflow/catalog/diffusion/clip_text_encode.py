"""ComfyUI's `CLIPTextEncode`: the `diffusion.clip-text-encode` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "diffusion.clip-text-encode"


NODE = NodeType(
    "diffusion.run",
    "diffusers",
    inputs={"clip": "CLIP"},
    outputs={"conditioning": ("CONDITIONING", "conditioning")},
    params={"text": str},
    defaults={"text": ""},
    lines=("text",),
    title="CLIPTextEncode",
    pack="diffusion",
    worker="text.CLIPTextEncode",
)
