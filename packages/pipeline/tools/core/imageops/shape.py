"""Size and placing: trim, resize, flip and turn."""

from __future__ import annotations

from pathlib import Path

from tools.core.imageops.base import Image, ImageChops, Operation, open_rgba, save, within


def _content(im: Image.Image) -> tuple[int, int, int, int]:
    """The box around what is drawn: what is not transparent, or not the corner's colour."""
    alpha = im.getchannel("A")
    if alpha.getextrema()[0] < 255:
        box = alpha.getbbox()
    else:
        box = ImageChops.difference(im.convert("RGB"), Image.new("RGB", im.size, im.getpixel((0, 0))[:3])).getbbox()
    if box is None:
        raise ValueError("there is nothing in the picture to trim to")
    return box


def trim(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    im = open_rgba(inputs["image"])
    pad = within(params["padding"], 0, 1024, "padding")
    cut = im.crop(_content(im))
    made = Image.new("RGBA", (cut.width + 2 * pad, cut.height + 2 * pad), (0, 0, 0, 0))
    made.paste(cut, (pad, pad))
    return {"image": save(made, out, "image")}


def resize(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    """To a width or a height, keeping the shape, or both; with neither, by `scale`."""
    im = open_rgba(inputs["image"])
    width, height = params["width"], params["height"]
    if width or height:
        width = width or round(im.width * height / im.height)
        height = height or round(im.height * width / im.width)
    else:
        if not 0 < params["scale"] <= 64:
            raise ValueError("scale must be above 0 and at most 64")
        width, height = round(im.width * params["scale"]), round(im.height * params["scale"])
    size = (within(width, 1, 8192, "width"), within(height, 1, 8192, "height"))
    how = {"nearest": Image.NEAREST, "smooth": Image.LANCZOS, "bilinear": Image.BILINEAR,
           "bicubic": Image.BICUBIC}.get(params["filter"])
    if how is None:
        raise ValueError("filter is nearest, bilinear, bicubic or smooth")
    return {"image": save(im.resize(size, how), out, "image")}


def flip(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    im = open_rgba(inputs["image"])
    if params["horizontal"]:
        im = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    if params["vertical"]:
        im = im.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    turns = within(params["quarter_turns"], 0, 3, "quarter_turns")
    if turns:  # clockwise
        im = im.rotate(-90 * turns, expand=True)
    return {"image": save(im, out, "image")}


OPERATIONS = (
    Operation("image.trim", "Trim to what is drawn", {"image": "image.png"}, {"image": "image.png"}, trim),
    Operation("image.resize", "Resize", {"image": "image.png"}, {"image": "image.png"}, resize),
    Operation("image.flip", "Flip and turn", {"image": "image.png"}, {"image": "image.png"}, flip),
)
