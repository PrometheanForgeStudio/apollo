"""Channels and transparency apart and together, as packed maps (ORM, Unity's mask map) are made."""

from __future__ import annotations

from pathlib import Path

from tools.core.imageops.base import Image, Operation, open_mask, open_rgba, save

CHANNELS = ("red", "green", "blue", "alpha")


def split_channels(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    bands = open_rgba(inputs["image"]).split()
    return {name: save(band, out, name) for name, band in zip(CHANNELS, bands)}


def combine_channels(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    """One picture from up to four grey ones. A channel left open is black, an open alpha is white."""
    if not inputs:
        raise ValueError("connect at least one channel")
    given = {name: open_mask(path) for name, path in inputs.items()}
    size = next(given[name].size for name in CHANNELS if name in given)
    for name, band in given.items():
        if band.size != size:
            raise ValueError(f"{name} is {band.width}x{band.height}, not {size[0]}x{size[1]} like the others")
    bands = [given.get(name) or Image.new("L", size, 255 if name == "alpha" else 0) for name in CHANNELS]
    made = Image.merge("RGBA" if "alpha" in given else "RGB", bands if "alpha" in given else bands[:3])
    return {"image": save(made, out, "image")}


def split_alpha(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    im = open_rgba(inputs["image"])
    return {"image": save(im.convert("RGB"), out, "image"), "mask": save(im.getchannel("A"), out, "mask")}


def set_alpha(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    """The mask becomes the picture's transparency, in place of what it had."""
    im = open_rgba(inputs["image"])
    im.putalpha(open_mask(inputs["mask"], im.size))
    return {"image": save(im, out, "image")}


OPERATIONS = (
    Operation("image.split-channels", "Split channels", {"image": "image.png"},
              {name: "image.png" for name in CHANNELS}, split_channels),
    Operation("image.combine-channels", "Combine channels", {name: "image.png" for name in CHANNELS},
              {"image": "image.png"}, combine_channels),
    Operation("image.split-alpha", "Split off transparency", {"image": "image.png"},
              {"image": "image.png", "mask": "image.png"}, split_alpha),
    Operation("image.set-alpha", "Set transparency", {"image": "image.png", "mask": "image.png"},
              {"image": "image.png"}, set_alpha),
)
