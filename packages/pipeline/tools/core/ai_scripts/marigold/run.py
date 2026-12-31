"""Albedo, roughness and metalness of a picture: `run.py <model folder> <picture> <out> <steps> <seed> <size>`.

Runs in the AI environment, offline.
"""

import sys
from pathlib import Path

import diffusers
import torch
from PIL import Image


def main() -> None:
    model, picture, out, steps, seed, size = sys.argv[1:]
    out = Path(out)
    device = "mps" if torch.backends.mps.is_available() else "cuda" if torch.cuda.is_available() else "cpu"
    kind = torch.float32 if device == "cpu" else torch.float16
    pipe = diffusers.MarigoldIntrinsicsPipeline.from_pretrained(model, variant="fp16", torch_dtype=kind).to(device)
    pipe.enable_attention_slicing()  # whole, attention does not fit in 16 GB
    image = Image.open(picture).convert("RGB")
    made = pipe(image, num_inference_steps=int(steps), processing_resolution=int(size),
                generator=torch.Generator(device="cpu").manual_seed(int(seed)))
    maps = pipe.image_processor.visualize_intrinsics(made.prediction, pipe.target_properties)[0]
    maps["albedo"].convert("RGB").save(out / "albedo.png")
    for name in ("roughness", "metallicity"):
        maps[name].convert("L").save(out / f"{name}.png")


if __name__ == "__main__":
    main()
