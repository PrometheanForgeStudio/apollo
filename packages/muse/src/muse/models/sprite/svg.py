"""Sprites as SVG: flat colour shapes, one group per part, for animating in a game or on the web."""
from __future__ import annotations

from functools import partial

import cv2
import numpy as np
from PIL import Image
from scipy import ndimage

import palette

DEFAULT_COLOURS = {True: 64, False: 32}     # pixel art, smooth art
SHARP = 55          # a turn of more than this many degrees stays a corner
LARGEST_TRACE = 3072    # smooth art is traced enlarged, up to four times but not past this side
INK = 22            # colours darker than this lightness (0-100) are drawn outlines


def _layers(sprite: Image.Image, colours: int) -> tuple[np.ndarray, list[tuple[int, str]]]:
    """Pixel art: (each pixel's colour number or -1, [(number, #rrggbb)] largest area first)."""
    a = np.asarray(sprite.convert("RGBA"))
    solid = a[..., 3] >= 128
    numbers = np.full(solid.shape, -1)
    if not solid.any():
        return numbers, []
    numbers[solid], chosen = palette.reduce(a[..., :3][solid], colours)
    return numbers, _by_area(numbers, chosen)


def _by_area(numbers: np.ndarray, chosen: np.ndarray) -> list[tuple[int, str]]:
    used, areas = np.unique(numbers[numbers >= 0], return_counts=True)
    return [(int(n), "#%02x%02x%02x" % tuple(chosen[n])) for n in used[np.argsort(-areas)]]


def _scale(size: tuple[int, int]) -> int:
    return max(1, min(4, LARGEST_TRACE // max(size)))


def _smooth_layers(sprite: Image.Image, colours: int) -> tuple[np.ndarray, list[tuple[int, str]]]:
    """Smooth art, the same at `_scale` times the size. The picture is enlarged before its colours
    are told apart, so an edge falls where the soft pixels put it and not on the pixel grid. The
    near-black colours become one, painted last, so drawn outlines stay unbroken."""
    a = np.asarray(sprite.convert("RGBA"))
    solid = a[..., 3] >= 128
    if not solid.any():
        return np.full(solid.shape, -1), []
    # Transparent pixels hold any colour at all; give them their neighbour's before enlarging.
    _, (iy, ix) = ndimage.distance_transform_edt(~solid, return_indices=True)
    rgb = np.ascontiguousarray(a[..., :3][iy, ix])
    _, chosen = palette.reduce(rgb[solid], colours)
    scale = _scale(sprite.size)

    def enlarge(plane: np.ndarray) -> np.ndarray:
        big = cv2.resize(plane, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        return cv2.GaussianBlur(big, (0, 0), 0.375 * scale)     # painted grain would become crumbs

    lab = cv2.cvtColor(enlarge(rgb), cv2.COLOR_RGB2LAB).astype(np.float32)
    reference = cv2.cvtColor(chosen[None], cv2.COLOR_RGB2LAB)[0].astype(np.float32)
    nearest = np.full(lab.shape[:2], np.inf, np.float32)
    numbers = np.full(lab.shape[:2], -1)
    for n, colour in enumerate(reference):
        distance = ((lab - colour) ** 2).sum(axis=-1)
        closer = distance < nearest
        nearest[closer], numbers[closer] = distance[closer], n
    numbers[enlarge(a[..., 3]) < 128] = -1

    ink = [n for n in range(len(reference)) if reference[n, 0] * 100 / 255 < INK]
    if not ink:
        return numbers, _by_area(numbers, chosen)
    line = max(ink, key=lambda n: np.count_nonzero(numbers == n))
    numbers[np.isin(numbers, ink)] = line
    order = _by_area(numbers, chosen)
    return numbers, sorted(order, key=lambda entry: entry[0] == line)


def _squares(mask: np.ndarray) -> str:
    """Pixel art: each run of pixels in a row as a rectangle, exact to the pixel."""
    out = []
    for y, row in enumerate(mask):
        ends = np.flatnonzero(np.diff(np.concatenate(([0], row.view(np.int8), [0]))))
        out += [f"M{x0} {y}h{x1 - x0}v1h-{x1 - x0}z" for x0, x1 in zip(ends[::2], ends[1::2])]
    return "".join(out)


def _curve(points: np.ndarray) -> str:
    """A closed outline through `points`, curved where it turns gently and sharp at corners."""
    n = len(points)
    into = points - np.roll(points, 1, axis=0)
    away = np.roll(points, -1, axis=0) - points
    cos = (into * away).sum(1) / np.maximum(np.linalg.norm(into, axis=1) * np.linalg.norm(away, axis=1), 1e-9)
    corner = cos < np.cos(np.radians(SHARP))
    tangent = np.where(corner[:, None], 0.0, (np.roll(points, -1, axis=0) - np.roll(points, 1, axis=0)) / 6)
    f = lambda p: f"{p[0]:.1f} {p[1]:.1f}"
    parts = [f"M{f(points[0])}"]
    for i in range(n):
        j = (i + 1) % n
        parts.append(f"C{f(points[i] + tangent[i])} {f(points[j] - tangent[j])} {f(points[j])}")
    return "".join(parts) + "z"


def _outlines(mask: np.ndarray, scale: int) -> str:
    """Outlines of a mask at `scale` times the picture's size, in picture pixels; holes come out
    through the evenodd rule."""
    contours, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    out = []
    for c in contours:
        if cv2.contourArea(c) < scale ** 2 * 6:         # a speck of under 6 picture pixels
            continue
        points = cv2.approxPolyDP(c, scale, True)[:, 0, :].astype(float)
        if len(points) >= 3:
            out.append(_curve((points + 0.5) / scale))
    return "".join(out)


def shapes(sprite: Image.Image, colours: int | None, pixel: bool) -> str:
    """The sprite's paths, painted largest colour first. In smooth art each shape has a hairline of
    its own colour around it, so no background shows between two neighbours."""
    scale = _scale(sprite.size)
    numbers, order = (_layers if pixel else _smooth_layers)(sprite, colours or DEFAULT_COLOURS[pixel])
    draw = _squares if pixel else partial(_outlines, scale=scale)
    out = []
    if not pixel and order:
        # Two neighbours simplified apart would let the background through; put the main colour
        # under them, kept inside the edge so it never fringes the outside.
        inside = cv2.erode((numbers >= 0).astype(np.uint8), np.ones((3, 3), np.uint8), iterations=scale)
        d = draw(inside > 0)
        if d:
            colour = max(order, key=lambda entry: np.count_nonzero(numbers == entry[0]))[1]
            out.append(f'<path fill="{colour}" fill-rule="evenodd" d="{d}"/>')
    for number, colour in order:
        d = draw(numbers == number)
        if d:
            edge = "" if pixel else f' stroke="{colour}" stroke-width="0.8" stroke-linejoin="round"'
            out.append(f'<path fill="{colour}"{edge} fill-rule="evenodd" d="{d}"/>')
    return "".join(out)


def document(width: int, height: int, body: str, pixel: bool) -> str:
    crisp = ' shape-rendering="crispEdges"' if pixel else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" '
            f'height="{height}"{crisp}>{body}</svg>\n')


def group(name: str, x: float, y: float, pivot: tuple[float, float], body: str) -> str:
    """One part, in place. Its own coordinates sit inside, so rotating the outer group turns it
    about its pivot."""
    px, py = x + pivot[0], y + pivot[1]
    return (f'<g id="{name}" data-pivot="{px:g} {py:g}" style="transform-origin:{px:g}px {py:g}px">'
            f'<g transform="translate({x:g} {y:g})">{body}</g></g>')
