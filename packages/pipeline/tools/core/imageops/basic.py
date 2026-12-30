"""The picture and mask operations of the basic nodes, behaving as their ComfyUI namesakes do.

A mask is white where something is to be done. Unlike ComfyUI's pictures, these keep their alpha.
"""

from __future__ import annotations

import re
from pathlib import Path

from tools.core.imageops.base import MAX_SIDE, Image, ImageChops, Operation, open_mask, open_rgba, save

METHODS = ("nearest-exact", "bilinear", "area", "bicubic", "lanczos")
CHANNELS = ("alpha", "red", "green", "blue")


def _filter(method: str) -> int:
    names = dict(zip(METHODS, ("NEAREST", "BILINEAR", "BOX", "BICUBIC", "LANCZOS")))
    if method not in names:
        raise ValueError(f"upscale_method is one of {', '.join(METHODS)}")
    return getattr(Image, names[method])


def mask_of(picture: Path, channel: str, out: Path) -> Path:
    """A channel as a mask. For alpha it is what is transparent, as ComfyUI's loaders give it."""
    if Image is None:
        raise ValueError("reading a mask needs Pillow, which is not installed")
    if channel not in CHANNELS:
        raise ValueError(f"channel is one of {', '.join(CHANNELS)}")
    band = open_rgba(picture).getchannel(channel[0].upper())
    return save(ImageChops.invert(band) if channel == "alpha" else band, out, "mask")


def _window(i: int, size: int, out: int) -> tuple[int, int]:
    return i * size // out, -(-(i + 1) * size // out)


def _area(im: Image.Image, width: int, height: int) -> Image.Image:
    """Each new pixel is the mean of the old ones its span touches."""
    wide = Image.new(im.mode, (width, im.height))
    for x in range(width):
        x0, x1 = _window(x, im.width, width)
        wide.paste(im.crop((x0, 0, x1, im.height)).resize((1, im.height), Image.BOX), (x, 0))
    made = Image.new(im.mode, (width, height))
    for y in range(height):
        y0, y1 = _window(y, im.height, height)
        made.paste(wide.crop((0, y0, width, y1)).resize((width, 1), Image.BOX), (0, y))
    return made


def _sized(im: Image.Image, width: int, height: int, method: str) -> Image.Image:
    """Resize as ComfyUI does: bilinear and bicubic take single points, with no smoothing when
    a picture gets smaller."""
    chosen = _filter(method)
    if max(width, height) > MAX_SIDE:
        raise ValueError(f"the result would be larger than {MAX_SIDE} pixels a side")
    if method in ("bilinear", "bicubic"):
        step = (im.width / width, 0, 0, 0, im.height / height, 0)
        return im.transform((width, height), Image.AFFINE, step, chosen)
    if method == "area":
        return _area(im, width, height)
    return im.resize((width, height), chosen)


def _resize(im: Image.Image, width: int, height: int, method: str, crop: str) -> Image.Image:
    if crop == "center":
        wide = width / height
        w, h = im.size
        if w / h > wide:
            keep = round(w - w * (wide / (w / h)))
            im = im.crop((keep // 2, 0, w - keep // 2, h))
        else:
            keep = round(h - h * ((w / h) / wide))
            im = im.crop((0, keep // 2, w, h - keep // 2))
    return _sized(im, width, height, method)


def _scale(inputs: dict, p: dict, out: Path) -> dict:
    im = open_rgba(inputs["image"])
    width, height = int(p["width"]), int(p["height"])
    if width < 0 or height < 0:
        raise ValueError("width and height are not negative")
    if width or height:     # 0 keeps the other's proportion
        width = width or max(1, round(im.width * height / im.height))
        height = height or max(1, round(im.height * width / im.width))
        im = _resize(im, width, height, p["upscale_method"], p["crop"])
    return {"image": save(im, out, "image")}


def _scale_by(inputs: dict, p: dict, out: Path) -> dict:
    im = open_rgba(inputs["image"])
    by = float(p["scale_by"])
    if not 0.01 <= by <= 8:
        raise ValueError("scale_by must be from 0.01 to 8")
    size = (max(1, round(im.width * by)), max(1, round(im.height * by)))
    return {"image": save(_sized(im, *size, p["upscale_method"]), out, "image")}


def _invert(inputs: dict, p: dict, out: Path) -> dict:
    im = open_rgba(inputs["image"])
    inverted = ImageChops.invert(im.convert("RGB")).convert("RGBA")
    inverted.putalpha(im.getchannel("A"))
    return {"image": save(inverted, out, "image")}


def _pad(inputs: dict, p: dict, out: Path) -> dict:
    """Grey around the picture, and a mask of what is new, fading into the padded edges."""
    im = open_rgba(inputs["image"])
    left, top, right, bottom = (int(p[k]) for k in ("left", "top", "right", "bottom"))
    feather = int(p["feathering"])
    if min(left, top, right, bottom, feather) < 0:
        raise ValueError("padding and feathering are not negative")
    size = (im.width + left + right, im.height + top + bottom)
    canvas = Image.new("RGBA", size, (127, 127, 127, 255))
    canvas.paste(im, (left, top))
    inner = Image.new("L", im.size, 0)
    if feather and feather * 2 < im.width and feather * 2 < im.height:
        far = feather + 1
        pixels = []
        for y in range(im.height):
            up, down = (y if top else far), (im.height - y if bottom else far)
            for x in range(im.width):
                near = min(up, down, x if left else far, im.width - x if right else far)
                pixels.append(int(((feather - near) / feather) ** 2 * 255) if near < feather else 0)
        inner.putdata(pixels)
    mask = Image.new("L", size, 255)
    mask.paste(inner, (left, top))
    return {"image": save(canvas, out, "image"), "mask": save(mask, out, "mask")}


def _crop(inputs: dict, p: dict, out: Path) -> dict:
    im = open_rgba(inputs["image"])
    x, y = min(max(0, int(p["x"])), im.width - 1), min(max(0, int(p["y"])), im.height - 1)
    box = (x, y, min(im.width, x + max(1, int(p["width"]))), min(im.height, y + max(1, int(p["height"]))))
    return {"image": save(im.crop(box), out, "image")}


def _composite(inputs: dict, p: dict, out: Path) -> dict:
    under = open_rgba(inputs["destination"])
    over = open_rgba(inputs["source"])
    if p["resize_source"]:
        over = _sized(over, *under.size, "bilinear")
    mask = open_mask(inputs["mask"]) if "mask" in inputs else Image.new("L", over.size, 255)
    if mask.size != over.size:
        mask = _sized(mask, *over.size, "bilinear")
    place = (max(0, int(p["x"])), max(0, int(p["y"])))
    layer = under.copy()
    layer.paste(over, place)
    where = Image.new("L", under.size, 0)
    where.paste(mask, place)
    return {"image": save(Image.composite(layer, under, where), out, "image")}


def _invert_mask(inputs: dict, p: dict, out: Path) -> dict:
    return {"mask": save(ImageChops.invert(open_mask(inputs["mask"])), out, "mask")}


def _mask_to_image(inputs: dict, p: dict, out: Path) -> dict:
    return {"image": save(open_mask(inputs["mask"]).convert("RGBA"), out, "image")}


def _image_to_mask(inputs: dict, p: dict, out: Path) -> dict:
    if p["channel"] not in CHANNELS:
        raise ValueError(f"channel is one of {', '.join(CHANNELS)}")
    return {"mask": save(open_rgba(inputs["image"]).getchannel(p["channel"][0].upper()), out, "mask")}


def _save(inputs: dict, p: dict, out: Path) -> dict:
    name = re.sub(r"[^A-Za-z0-9_-]+", "-", str(p.get("filename_prefix") or "")).strip("-")[:60]
    return {"image": save(open_rgba(inputs["images"]), out, name or "image")}


def _preview(inputs: dict, p: dict, out: Path) -> dict:
    return {"image": save(open_rgba(inputs["images"]), out, "preview")}


def _op(name: str, title: str, run, inputs: tuple[str, ...], outputs: tuple[str, ...] = ("image",)) -> Operation:
    kinds = {port: "image" for port in inputs}
    return Operation(f"image.basic.{name}", title, kinds, {port: "image.png" for port in outputs}, run)


OPERATIONS = (
    _op("scale", "Scale a picture to a size", _scale, ("image",)),
    _op("scale-by", "Scale a picture by a factor", _scale_by, ("image",)),
    _op("invert", "Invert a picture's colours", _invert, ("image",)),
    _op("pad", "Pad a picture for outpainting", _pad, ("image",), ("image", "mask")),
    _op("crop", "Crop a picture", _crop, ("image",)),
    _op("composite", "Put one picture on another through a mask", _composite, ("destination", "source", "mask")),
    _op("invert-mask", "Invert a mask", _invert_mask, ("mask",), ("mask",)),
    _op("mask-to-image", "A mask as a picture", _mask_to_image, ("mask",)),
    _op("image-to-mask", "A channel as a mask", _image_to_mask, ("image",), ("mask",)),
    _op("save", "Keep a picture under a name", _save, ("images",)),
    _op("preview", "Show a picture", _preview, ("images",)),
)
