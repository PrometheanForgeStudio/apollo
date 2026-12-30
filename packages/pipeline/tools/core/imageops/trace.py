"""A picture traced into SVG shapes, one path for each colour. For flat art and pixel art: a
photograph comes out as a great many small shapes."""

from __future__ import annotations

from pathlib import Path

from tools.core.imageops.base import Image, open_rgba, within

LARGEST_PX = 2048
ALIKE = 12  # colours closer than this in every channel are one: two shades of a flat background


def _loops(cells: set[tuple[int, int]]) -> list[list[tuple[int, int]]]:
    """The outlines of a set of pixels, along the pixel edges."""
    edges: dict[tuple[int, int], list[tuple[int, int]]] = {}
    for x, y in cells:
        for neighbour, start, end in (((x, y - 1), (x, y), (x + 1, y)), ((x + 1, y), (x + 1, y), (x + 1, y + 1)),
                                      ((x, y + 1), (x + 1, y + 1), (x, y + 1)), ((x - 1, y), (x, y + 1), (x, y))):
            if neighbour not in cells:
                edges.setdefault(start, []).append(end)
    loops = []
    while edges:
        start = next(iter(edges))
        loop, at = [], start
        while True:
            loop.append(at)
            onward = edges[at]
            following = onward.pop()
            if not onward:
                del edges[at]
            at = following
            if at == start:
                break
        loops.append(loop)
    return loops


def _corners(loop: list) -> list:
    """Without the points in the middle of a straight run."""
    n = len(loop)
    return [p for i, p in enumerate(loop)
            if (p[0] - loop[i - 1][0]) * (loop[(i + 1) % n][1] - p[1])
            != (p[1] - loop[i - 1][1]) * (loop[(i + 1) % n][0] - p[0])]


def _simplify(points: list, tolerance: float) -> list:
    """Ramer-Douglas-Peucker on an open line."""
    keep, spans = {0, len(points) - 1}, [(0, len(points) - 1)]
    while spans:
        first, last = spans.pop()
        (ax, ay), (bx, by) = points[first], points[last]
        length = ((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5
        far, worst = None, tolerance
        for i in range(first + 1, last):
            x, y = points[i]
            off = (abs((bx - ax) * (ay - y) - (ax - x) * (by - ay)) / length if length
                   else ((x - ax) ** 2 + (y - ay) ** 2) ** 0.5)
            if off > worst:
                far, worst = i, off
        if far is not None:
            keep.add(far)
            spans += [(first, far), (far, last)]
    return [points[i] for i in sorted(keep)]


def _area(loop: list) -> float:
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(loop, loop[1:] + loop[:1]))) / 2


def to_svg(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    image = open_rgba(inputs["image"])
    if max(image.size) > LARGEST_PX:
        raise ValueError(f"a picture to trace is at most {LARGEST_PX} pixels a side: resize it first")
    colours = int(within(params["colours"], 2, 64, "colours"))
    tolerance = within(params["tolerance"], 0, 10, "tolerance")
    smallest = within(params["smallest_px"], 0, 10000, "smallest_px")
    flat = image.convert("RGB").quantize(colours, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    palette = flat.getpalette()
    width, height = image.size
    cells: dict[int, set] = {}
    for n, (index, alpha) in enumerate(zip(flat.tobytes(), image.getchannel("A").tobytes())):
        if alpha >= 128:
            cells.setdefault(index, set()).add((n % width, n // width))
    paths = []
    colour_of = {index: palette[index * 3:index * 3 + 3] for index in cells}
    kept: list[int] = []
    for index in sorted(cells, key=lambda i: -len(cells[i])):
        near = next((k for k in kept if max(map(lambda a, b: abs(a - b), colour_of[index], colour_of[k])) < ALIKE),
                    None)
        if near is None:
            kept.append(index)
        else:
            cells[near] |= cells.pop(index)
    # Stacked, the widest colour first: each layer also covers every colour drawn after it, so
    # simplified outlines leave no gap between neighbours.
    under = set().union(*cells.values())
    for index, found in sorted(cells.items(), key=lambda item: -len(item[1])):
        shapes = []
        layer = _loops(under)
        under -= found
        for loop in layer:
            loop = _corners(loop)
            if _area(loop) < smallest:
                continue
            if tolerance:
                half = len(loop) // 2
                loop = _simplify(loop[:half + 1], tolerance)[:-1] + _simplify(loop[half:] + loop[:1], tolerance)[:-1]
            if len(loop) > 2:
                shapes.append("M" + " ".join(f"{x},{y}" for x, y in loop) + "Z")
        if shapes:
            fill = "#%02x%02x%02x" % tuple(palette[index * 3:index * 3 + 3])
            paths.append(f'<path fill="{fill}" fill-rule="evenodd" d="{"".join(shapes)}"/>')
    if not paths:
        raise ValueError("the picture has nothing opaque to trace")
    out.mkdir(parents=True, exist_ok=True)
    path = out / "drawing.svg"
    path.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
                    f'viewBox="0 0 {width} {height}">\n' + "\n".join(paths) + "\n</svg>\n", encoding="utf-8")
    return {"svg": path}
