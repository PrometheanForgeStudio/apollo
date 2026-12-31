"""Qwen-Image in Direct3D-V3's environment: a cut-out picture in, its surface normal map out.

The prompt, size and call are upstream's (`infer.py`). The picture is first put on a white square,
so that a wide or tall one is not stretched by the square the editor draws.
"""

from __future__ import annotations

import argparse
from pathlib import Path


def main() -> None:
    ap = argparse.ArgumentParser()
    for name in ("image", "out"):
        ap.add_argument(name)
    for name in ("--code", "--model"):
        ap.add_argument(name, required=True)
    ap.add_argument("--seed", type=int, default=2026)
    args = ap.parse_args()

    import torch
    from diffusers import QwenImage21Pipeline
    from PIL import Image

    cut = Image.open(args.image).convert("RGBA")
    side = max(cut.size)
    square = Image.new("RGBA", (side, side), "white")
    square.alpha_composite(cut, ((side - cut.width) // 2, (side - cut.height) // 2))
    prompt = (Path(args.code) / "assets" / "prompt_normal.txt").read_text(encoding="utf-8").strip()
    editor = QwenImage21Pipeline.from_pretrained(args.model, torch_dtype=torch.bfloat16, local_files_only=True)
    editor.enable_model_cpu_offload(device="cuda")
    generator = torch.Generator(device="cuda").manual_seed(args.seed)
    editor(image=square.convert("RGB"), prompt=prompt, width=1280, height=1280,
           generator=generator).images[0].save(args.out)


if __name__ == "__main__":
    main()
