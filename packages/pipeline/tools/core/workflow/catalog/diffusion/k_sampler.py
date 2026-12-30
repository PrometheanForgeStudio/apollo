"""ComfyUI's `KSampler`: the `diffusion.k-sampler` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "diffusion.k-sampler"


NODE = NodeType(
    "diffusion.run",
    "diffusers",
    inputs={"model": "MODEL", "positive": "CONDITIONING", "negative": "CONDITIONING", "latent_image": "LATENT"},
    outputs={"latent": ("LATENT", "latent")},
    params={"seed": int, "steps": int, "cfg": float, "sampler_name": str, "scheduler": str, "denoise": float},
    defaults={"steps": 20, "cfg": 8.0, "sampler_name": "euler", "scheduler": "normal", "denoise": 1.0},
    limits={"steps": (1, 200), "cfg": (0, 100), "denoise": (0, 1)},
    choices={"sampler_name": ("euler", "euler_ancestral", "heun", "dpmpp_2m", "ddim", "uni_pc", "lcm"),
             "scheduler": ("normal", "karras", "exponential")},
    title="KSampler",
    pack="diffusion",
    worker="sample.KSampler",
)
