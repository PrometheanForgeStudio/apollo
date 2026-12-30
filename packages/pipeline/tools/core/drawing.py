"""A drawing written as SVG: what it may contain, and how Godot renders it.

Godot draws it with the same library it imports SVG with, so the picture is what the game shows.
"""

from __future__ import annotations

import json
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

from tools.core import procs

SVG_LIMIT = 200_000
SIDE_LIMIT = 4096
# What would run something, or bring in a file or a raster picture from outside the drawing.
FORBIDDEN = ("script", "foreignObject", "image")

RENDER_GD = """extends SceneTree

func _init() -> void:
	var args := OS.get_cmdline_user_args()
	var image := Image.new()
	var error := image.load_svg_from_string(FileAccess.get_file_as_string(args[0]), float(args[1]))
	if error == OK:
		error = image.save_png(args[2])
	if error == OK:
		var used := image.get_used_rect()
		var report := {"width": image.get_width(), "height": image.get_height(),
			"used": [used.position.x, used.position.y, used.size.x, used.size.y]}
		FileAccess.open(args[3], FileAccess.WRITE).store_string(JSON.stringify(report))
	quit(0 if error == OK else 1)
"""


def _number(text: str | None) -> float | None:
    try:
        return float(str(text).strip().removesuffix("px"))
    except ValueError:
        return None


def parse(svg: str) -> tuple[float, float]:
    """The drawing's own width and height. Raises ValueError for what Apollo does not render."""
    if len(svg) > SVG_LIMIT:
        raise ValueError(f"an SVG drawing has at most {SVG_LIMIT} characters")
    if "<!DOCTYPE" in svg or "<!ENTITY" in svg:
        raise ValueError("an SVG drawing may not declare a DOCTYPE or entities")
    try:
        root = ET.fromstring(svg)
    except ET.ParseError as e:
        raise ValueError(f"not an SVG: {e}") from e
    if root.tag.rsplit("}", 1)[-1] != "svg":
        raise ValueError("not an SVG: the outermost element is not <svg>")
    for element in root.iter():
        name = element.tag.rsplit("}", 1)[-1]
        if name in FORBIDDEN:
            raise ValueError(f"<{name}> is not allowed: draw with shapes only")
        for key, value in element.attrib.items():
            if key.rsplit("}", 1)[-1] == "href" and not value.startswith("#"):
                raise ValueError("a link may only point inside the drawing (#id)")
    box = (root.get("viewBox") or "").replace(",", " ").split()
    size = [_number(v) for v in box[2:]] if len(box) == 4 else [_number(root.get("width")), _number(root.get("height"))]
    if len(size) != 2 or any(v is None or not v > 0 for v in size):
        raise ValueError("give the drawing a viewBox, or a width and height")
    return size[0], size[1]


def render(godot: str, svg: Path, scale: float, work: Path, log: Path, timeout_s: float | None,
           cancelled) -> tuple[Path, dict]:
    """The PNG of `svg` at `scale`, and what Godot measured."""
    project = work / "render"
    shutil.rmtree(project, ignore_errors=True)
    project.mkdir(parents=True)
    (project / "project.godot").write_text("config_version=5\n", encoding="utf-8")
    (project / "render.gd").write_text(RENDER_GD, encoding="utf-8")
    png, report = work / "drawing.png", work / "report.json"
    procs.run([godot, "--headless", "--path", project, "-s", "res://render.gd", "--",
               svg.resolve(), scale, png.resolve(), report.resolve()],
              log, cwd=project, timeout_s=timeout_s, cancelled=cancelled)
    if not (png.is_file() and report.is_file()):
        raise RuntimeError("Godot did not render the drawing; see the log")
    return png, json.loads(report.read_text(encoding="utf-8"))
