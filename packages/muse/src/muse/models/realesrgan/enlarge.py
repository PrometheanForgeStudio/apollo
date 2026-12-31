"""A picture at four times its size, by Real-ESRGAN. Run with the AI venv's Python.

    enlarge.py <picture> <weights> <out.png>
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image

import upscale

SIDE = 2048     # of the picture taken in: the result is four times it


def main() -> int:
    source, weights, out = (Path(a) for a in sys.argv[1:4])
    im = Image.open(source).convert("RGBA")
    if max(im.size) > SIDE:
        print(f"HERO_ERROR the picture is larger than {SIDE} pixels a side; the result would not fit")
        return 1
    big = upscale.upscale(upscale.load(weights), np.asarray(im.convert("RGB"), dtype=np.float32) / 255.0)
    made = Image.fromarray(np.clip(np.round(big * 255), 0, 255).astype(np.uint8))
    # The network reads colour only; transparency is enlarged the plain way.
    if im.getchannel("A").getextrema()[0] < 255:
        made.putalpha(im.getchannel("A").resize(made.size, Image.Resampling.LANCZOS))
    made.save(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
