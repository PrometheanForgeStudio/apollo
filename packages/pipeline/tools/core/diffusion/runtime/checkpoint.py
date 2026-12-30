"""Loading a single-file checkpoint into its three parts."""

from __future__ import annotations

import torch
from diffusers import StableDiffusionPipeline

import apollo

from .device import pick


class CheckpointLoaderSimple(apollo.Node):
    def run(self, ckpt_name: str, file: str, config: str, identity: str):
        device, dtype = pick()
        print(f"loading {ckpt_name} on {device}", flush=True)
        pipe = StableDiffusionPipeline.from_single_file(
            file, config=config, local_files_only=True, torch_dtype=torch.float32,
            safety_checker=None, feature_extractor=None, requires_safety_checker=False)
        # The text encoder and the VAE stay in full precision: in half they can give black pictures.
        model = {"unet": pipe.unet.to(device, dtype).eval(), "scheduler": dict(pipe.scheduler.config)}
        if device == "mps":
            # Above 512x512 whole attention fills unified memory, and a step takes ten times longer.
            model["unet"].set_attention_slice("auto")
        clip = {"tokenizer": pipe.tokenizer, "encoder": pipe.text_encoder.to(device).eval(), "skip": 1}
        return model, clip, pipe.vae.to(device).eval()
