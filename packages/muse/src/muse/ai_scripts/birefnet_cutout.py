"""Remove an image's background with BiRefNet (ZhengPeng7/BiRefNet, MIT) on torch/MPS.

Reads an image, writes an RGBA cutout PNG. Called by the birefnet provider from the mlx venv.
Arguments: <input.png> <output.png> [--device mps|cpu] [--size 1024]
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from transformers import AutoModelForImageSegmentation


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("output")
    ap.add_argument("--device", default="mps", choices=("mps", "cpu"))
    ap.add_argument("--size", type=int, default=1024)
    args = ap.parse_args()

    log = sys.stderr
    print(f"[birefnet] loading {args.input}", file=log)

    source = Image.open(args.input)
    if "A" in source.getbands() and source.getchannel("A").getextrema()[0] < 250:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        source.convert("RGBA").save(out_path)
        print("[birefnet] the picture is already cut out; kept as it is", file=log)
        return 0

    model_id = "ZhengPeng7/BiRefNet"
    t0 = time.time()
    model = AutoModelForImageSegmentation.from_pretrained(model_id, trust_remote_code=True)
    device = args.device if (args.device == "cpu" or torch.backends.mps.is_available()) else "cpu"
    if device != args.device:
        print(f"[birefnet] {args.device} unavailable, falling back to cpu", file=log)
    model.to(device)
    model.eval()
    print(f"[birefnet] model loaded in {time.time()-t0:.1f}s on {device}", file=log)

    img = Image.open(args.input).convert("RGB")
    orig_w, orig_h = img.size

    inp = img.resize((args.size, args.size), Image.LANCZOS)
    arr = np.asarray(inp, dtype=np.float32) / 255.0
    mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
    std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
    arr = (arr - mean) / std
    tensor = torch.from_numpy(arr).permute(2, 0, 1).unsqueeze(0).to(device)
    if device == "mps":
        tensor = tensor.half()

    t0 = time.time()
    with torch.no_grad():
        out = model(tensor)
    if isinstance(out, (list, tuple)):
        out = out[-1]
    pred = torch.sigmoid(out)[0, 0].float().cpu().numpy()
    print(f"[birefnet] inference {time.time()-t0:.1f}s", file=log)

    matte = (pred * 255).clip(0, 255).astype(np.uint8)
    matte_img = Image.fromarray(matte).resize((orig_w, orig_h), Image.LANCZOS)
    rgba = Image.merge("RGBA", (*img.split(), matte_img))
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    rgba.save(out_path)
    print(f"[birefnet] wrote {out_path}", file=log)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
