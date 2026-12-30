"""ComfyUI's `CLIPSetLastLayer`: the `diffusion.clip-set-last-layer` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "diffusion.clip-set-last-layer"


NODE = NodeType(
    "diffusion.run",
    "diffusers",
    inputs={"clip": "CLIP"},
    outputs={"clip": ("CLIP", "clip")},
    params={"stop_at_clip_layer": int},
    defaults={"stop_at_clip_layer": -1},
    limits={"stop_at_clip_layer": (-24, -1)},
    title="CLIPSetLastLayer",
    pack="diffusion",
    worker="text.CLIPSetLastLayer",
)
