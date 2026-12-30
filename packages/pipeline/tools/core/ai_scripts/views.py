"""Pictures for a front + back build. Run in the AI venv (NumPy, Pillow).

    views.py rig <front.png> <back.png> <engine views folder> <paint folder> [<right.png> [<left.png>]]
    views.py grey <cutout.png> <out.png>
    views.py framing <old cutout.png> <new cutout.png>
    views.py flat <picture> <out.png>
    views.py brush-guide <picture> <stroke.png> <guide.png>
    views.py brush-paste <picture> <stroke.png> <drawn.png> <out.png>

`rig` puts each cut-out on a transparent square and writes the cameras: front and back half a turn
apart, and with a right side also the sides (the left one is the right one mirrored unless given).
The sides only shape the model; the paint folder holds the front and the back.
Framing, cameras and the grey backdrop are adapted from image-to-3dlab (Apache-2.0, commit
019edc4, scripts/pixal3d_generate.py and image_to_3dlab/back_view.py); see THIRD_PARTY_NOTICES.md.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageFilter

FOV = 0.3490658503988659          # the 20 degree camera the weights are designed around
GAUGE_CAMERA = np.array([[1.0, 0.0, 0.0, 0.0], [0.0, 0.0, -1.0, -2.83564091],
                         [0.0, 1.0, 0.0, 0.0], [0.0, 0.0, 0.0, 1.0]])
# Degrees about the vertical axis, in the order the engine expects. The subject faces the front camera.
SIDES = {"front": 0, "right": 270, "back": 180, "left": 90}
VIEW_SIZE = 768
GREY = 236


def cut_out(path: Path) -> Image.Image:
    image = Image.open(path)
    rgba = image.convert("RGBA")
    if rgba.getchannel("A").getextrema()[0] > 128:
        raise SystemExit(f"{path.name} still has its background: a cut-out with transparency is needed")
    return rgba


def crop(rgba: Image.Image) -> Image.Image:
    box = rgba.getchannel("A").point(lambda a: 255 if a > 128 else 0).getbbox()
    return rgba.crop(box) if box else rgba


def pad_views(cuts: dict, size: int) -> dict:
    """Each subject centred on a transparent square.

    Front and back: each picture's longer side fills 90%. With sides: one shared height, so a long
    side is not drawn as large as a narrow front, which would build a short model.
    """
    subjects = {side: crop(cut) for side, cut in cuts.items()}
    if "right" in subjects:
        height = 0.9 * size / max(max(s.width, s.height) / s.height for s in subjects.values())
        scales = {side: height / s.height for side, s in subjects.items()}
    else:
        scales = {side: 0.9 * size / max(s.width, s.height) for side, s in subjects.items()}
    out = {}
    for side, subject in subjects.items():
        resized = subject.resize((max(1, round(subject.width * scales[side])),
                                  max(1, round(subject.height * scales[side]))), Image.LANCZOS)
        canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        canvas.paste(resized, ((size - resized.width) // 2, (size - resized.height) // 2), resized)
        out[side] = canvas
    return out


def turn(degrees: float) -> np.ndarray:
    c, s = np.cos(np.radians(degrees)), np.sin(np.radians(degrees))
    return np.round(np.array([[c, -s, 0, 0], [s, c, 0, 0], [0, 0, 1.0, 0], [0, 0, 0, 1.0]]), 12)


def write_views(pictures: dict, folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    frames = []
    for side, degrees in SIDES.items():
        if side not in pictures:
            continue
        name = f"view_{degrees:03d}.png"
        pictures[side].save(folder / name)
        frames.append({"file_path": name, "camera_angle_x": FOV,
                       "transform_matrix": (turn(degrees) @ GAUGE_CAMERA).tolist()})
    rig = {"camera_angle_x": FOV, "mesh_scale": 1, "frames": frames}
    (folder / "transforms.json").write_text(json.dumps(rig, indent=2) + "\n")


# The picture brush, adapted from image-to-3dlab (viewer/image_api.py): the generator sees the
# picture with the painted area flat grey (shown the old pixels, it draws them again), and only that
# area, grown a little and feathered, is pasted back.
BRUSH_GROW, BRUSH_FEATHER, BRUSH_GREY = 6, 3, 200


def opaque(path: Path) -> Image.Image:
    rgba = Image.open(path).convert("RGBA")
    return Image.alpha_composite(Image.new("RGBA", rgba.size, (GREY, GREY, GREY, 255)), rgba).convert("RGB")


def painted(stroke: Path, size: tuple) -> Image.Image:
    """The stroke (white = redraw, any size) at `size`, grown by a few pixels."""
    mask = Image.open(stroke).convert("L").resize(size).point(lambda v: 255 if v > 127 else 0)
    if not mask.getbbox():
        raise SystemExit("the mask has nothing painted on it")
    return mask.filter(ImageFilter.MaxFilter(BRUSH_GROW * 2 + 1))


def brush_guide(picture: Path, stroke: Path, out: Path) -> None:
    base = opaque(picture)
    # The generator draws sides that are multiples of 32, up to 1536.
    scale = min(1.0, 1536 / max(base.size))
    size = tuple(max(256, round(n * scale / 32) * 32) for n in base.size)
    base = base.resize(size, Image.LANCZOS)
    Image.composite(Image.new("RGB", size, (BRUSH_GREY,) * 3), base, painted(stroke, size)).save(out)


def brush_paste(picture: Path, stroke: Path, drawn: Path, out: Path) -> None:
    base = opaque(picture)
    grown = painted(stroke, base.size)
    feathered = ImageChops.lighter(grown, grown.filter(ImageFilter.GaussianBlur(BRUSH_FEATHER)))
    Image.composite(Image.open(drawn).convert("RGB").resize(base.size, Image.LANCZOS), base, feathered).save(out)


# A skin paints the new picture onto the old shape, so its cut-out has to sit where the old one did.
# The tolerance (a share of the picture) is image-to-3dlab's (viewer/skins_api.py).
FRAMING_TOLERANCE = 0.02


def framing(old: Path, new: Path) -> None:
    boxes = []
    for path in (old, new):
        rgba = cut_out(path)
        box = rgba.getchannel("A").point(lambda v: 255 if v > 128 else 0).getbbox()
        if not box:
            raise SystemExit(f"{path.name}: the cut-out is empty")
        boxes.append((box[0] / rgba.width, box[1] / rgba.height, box[2] / rgba.width, box[3] / rgba.height))
    drift = max(abs(a - b) for a, b in zip(*boxes))
    print(f"FRAMING drift {drift:.4f}")
    if drift > FRAMING_TOLERANCE:
        raise SystemExit(f"the new picture's cut-out is {drift:.0%} off the original's, so the paint would slide: "
                         "a light part may have been lost to the background, or the pose moved. "
                         "Try again with another seed (skin_seed) or other words")


def main(argv: list[str]) -> int:
    if argv[0] == "framing":
        framing(Path(argv[1]), Path(argv[2]))
        return 0
    if argv[0] == "flat":
        rgba = Image.open(argv[1]).convert("RGBA")  # any picture, unlike `grey`, which wants a cut-out
        Image.alpha_composite(Image.new("RGBA", rgba.size, (GREY, GREY, GREY, 255)), rgba).convert("RGB").save(argv[2])
        return 0
    if argv[0] == "brush-guide":
        brush_guide(*(Path(a) for a in argv[1:4]))
        return 0
    if argv[0] == "brush-paste":
        brush_paste(*(Path(a) for a in argv[1:5]))
        return 0
    if argv[0] == "grey":
        rgba = cut_out(Path(argv[1]))
        Image.alpha_composite(Image.new("RGBA", rgba.size, (GREY, GREY, GREY, 255)), rgba).convert("RGB").save(argv[2])
        return 0
    front, back, engine_views, paint_views = (Path(a) for a in argv[1:5])
    cuts = {"front": cut_out(front), "back": cut_out(back)}
    if len(argv) > 5:
        cuts["right"] = cut_out(Path(argv[5]))
        cuts["left"] = (cut_out(Path(argv[6])) if len(argv) > 6
                        else cuts["right"].transpose(Image.Transpose.FLIP_LEFT_RIGHT))
    write_views(pad_views(cuts, VIEW_SIZE), engine_views)
    # Pixel Match reads copies at the pictures' own size, framed the same way; never the sides.
    large = pad_views(cuts, max(VIEW_SIZE, *(n for cut in cuts.values() for n in cut.size)))
    write_views({side: large[side] for side in ("front", "back")}, paint_views)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
