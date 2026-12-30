"""Other file formats: GIF put together and taken apart, and a picture saved as something else."""

from __future__ import annotations

from pathlib import Path

from tools.core.imageops.base import Image, Operation, colour, open_rgba, save_json, within
from tools.core.imageops.sprite import _sheet
from tools.core.imageops.trace import to_svg

FRAMES = 256
FORMATS = {"png": "png", "jpeg": "jpg", "webp": "webp", "tga": "tga", "tiff": "tiff", "avif": "avif"}


def gif(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    if not inputs:
        raise ValueError("connect at least one frame")
    fps = within(params["fps"], 1, 50, "fps")  # a GIF counts in hundredths, and players slow anything faster
    frames = [open_rgba(inputs[k]) for k in sorted(inputs, key=lambda k: int(k.rsplit("_", 1)[1]))]
    size = (max(f.width for f in frames), max(f.height for f in frames))
    placed = []
    for f in frames:
        canvas = Image.new("RGBA", size, (0, 0, 0, 0))
        canvas.paste(f, ((size[0] - f.width) // 2, (size[1] - f.height) // 2))
        placed.append(canvas)
    out.mkdir(parents=True, exist_ok=True)
    path = out / "image.gif"
    placed[0].save(path, "GIF", save_all=True, append_images=placed[1:], duration=round(1000 / fps), disposal=2,
                   **({"loop": 0} if params["loop"] else {}))
    return {"image": path}


def gif_frames(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    """The frames as a sheet, with the speed in the layout."""
    frames, durations = [], []
    with Image.open(inputs["image"]) as im:
        count = getattr(im, "n_frames", 1)
        if count > FRAMES:
            raise ValueError(f"the GIF has {count} frames, more than {FRAMES}")
        for i in range(count):
            im.seek(i)
            frames.append(im.convert("RGBA"))
            durations.append(im.info.get("duration") or 100)
    made = _sheet(frames, [f"frame_{i + 1}" for i in range(len(frames))],
                  within(params["columns"], 0, 256, "columns"), 0, out)
    import json

    layout = json.loads(made["layout"].read_text(encoding="utf-8"))
    layout["fps"] = round(1000 * len(durations) / sum(durations), 2)
    for place, ms in zip(layout["frames"], durations):
        place["ms"] = ms
    made["layout"] = save_json(layout, out, "layout")
    return made


def convert(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    """Saved in another format. JPEG has no transparency: it is laid on `background`."""
    im = open_rgba(inputs["image"])
    kind = params["format"]
    if kind not in FORMATS:
        raise ValueError(f"format is one of {', '.join(FORMATS)}")
    quality = within(params["quality"], 1, 100, "quality")
    options: dict = {}
    if kind == "jpeg":
        flat = Image.new("RGBA", im.size, (*colour(params["background"]), 255))
        im = Image.alpha_composite(flat, im).convert("RGB")
        options = {"quality": quality}
    elif kind == "webp":
        options = {"quality": quality, "lossless": params["lossless"]}
    elif kind == "avif":
        options = {"quality": quality}
    elif kind == "tga" and params["compress"]:
        options = {"compression": "tga_rle"}
    elif kind == "tiff" and params["compress"]:
        options = {"compression": "tiff_deflate"}
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"image.{FORMATS[kind]}"
    try:
        im.save(path, kind.upper(), **options)
    except KeyError:
        raise ValueError(f"this Pillow cannot write {kind}") from None
    return {"image": path}


def metadata(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    """What a picture file says about itself: its size and form, and the text written into it, such
    as the settings a generator saved in a PNG."""
    with Image.open(inputs["image"]) as im:
        text = {str(k): v[:20_000] for k, v in im.info.items() if isinstance(v, str)}
        said = {"format": im.format, "width": im.width, "height": im.height, "mode": im.mode,
                "frames": getattr(im, "n_frames", 1), "text": text}
    return {"metadata": save_json(said, out, "metadata")}


OPERATIONS = (
    Operation("image.metadata", "Read a picture's metadata", {"image": "image.png"}, {"metadata": "report.json"},
              metadata),
    Operation("image.to-svg", "Trace into SVG", {"image": "image.png"}, {"svg": "image.svg"}, to_svg),
    Operation("image.gif", "Make a GIF", {"image_1": "image.png"}, {"image": "image.gif"}, gif),
    Operation("image.gif-frames", "Take a GIF apart", {"image": "image.gif"},
              {"sheet": "image.png", "layout": "report.json"}, gif_frames),
    Operation("image.convert", "Save in another format", {"image": "image.png"}, {"image": "image.png"}, convert),
)
