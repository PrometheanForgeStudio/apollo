"""Words drawn as a picture, in Pillow's own font."""

from __future__ import annotations

from pathlib import Path

from tools.core.imageops.base import Image, ImageDraw, Operation, colour, save, within


def _wrap(text: str, font, width: int) -> list[str]:
    """Broken between words to fit the width; a word wider than it stays whole on its line."""
    lines = []
    for paragraph in text.split("\n"):
        line = ""
        for word in paragraph.split():
            longer = f"{line} {word}" if line else word
            if line and font.getlength(longer) > width:
                lines.append(line)
                line = word
            else:
                line = longer
        lines.append(line)
    return lines


def render(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    from PIL import ImageFont  # type: ignore

    text = str(params.get("text") or "")[:20000]
    if not text.strip():
        raise ValueError("there is no text to draw")
    width = within(params["width"], 16, 8192, "width")
    padding = within(params["padding"], 0, (width - 1) // 2, "padding")
    size = within(params["size"], 4, 512, "size")
    spacing = params["line_spacing"]
    if not 0.5 <= spacing <= 4:
        raise ValueError("line_spacing must be from 0.5 to 4")
    font = ImageFont.load_default(size)
    lines = _wrap(text, font, width - 2 * padding)
    step = round(size * spacing)
    height = within(len(lines) * step + 2 * padding, 1, 8192, "the height the text needs")
    clear = str(params["background"]).strip().lower() in ("", "none", "transparent")
    made = Image.new("RGBA", (width, height), (0, 0, 0, 0) if clear else (*colour(params["background"]), 255))
    draw = ImageDraw.Draw(made)
    ink = (*colour(params["colour"]), 255)
    for i, line in enumerate(lines):
        draw.text((padding, padding + i * step), line, font=font, fill=ink)
    return {"image": save(made, out, "image")}


OPERATIONS = (
    Operation("image.text", "Write text as a picture", {}, {"image": "image.png"}, render),
)
