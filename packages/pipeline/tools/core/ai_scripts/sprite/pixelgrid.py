"""Turn painted "pixel art" into real pixels.

Image models draw pixel art as large soft blocks on a fine canvas: the blocks are not a whole number
of pixels wide, their edges blur, their colour wobbles and the grid often drifts across the picture.
This finds the block size from where the colour changes, places the grid lines, and keeps one colour
per block. Only a picture whose edges mostly run straight across or straight down is painted blocks;
for one that does, two ways, the first that works:

- an even grid: one block size and offset explain the whole picture;
- a drifting grid: a block size repeats in small stretches, so each grid line follows the nearest
  real edge.
"""
from __future__ import annotations

import numpy as np
from scipy import ndimage

SMALLEST, LARGEST = 3.0, 96.0    # block pitch looked for in an even grid, in picture pixels
STRONG = 0.55                    # a period this close to the best one counts as the grid too
LEAST = 0.18                     # below this, edges do not repeat evenly
DRIFTING = 24.0                  # largest block looked for in a drifting grid
STRAIGHT = 0.70                  # share of clear edges that are horizontal or vertical. Set from a few
                                 # pictures: smooth art measured 0.43 to 0.68, painted pixel art 0.72 up
REPEATS = 1.3                    # how far the block size must stand out of the other periods
REACH = 0.35                     # a drifting line may move this share of a block to meet an edge


def edges(rgba: np.ndarray, axis: int) -> np.ndarray:
    """How much colour changes between neighbouring columns (axis 1) or rows (axis 0). Index i is
    the boundary at i + 1. Weak changes are noise inside a block and are ignored."""
    a = rgba.astype(float)
    a[..., :3] *= a[..., 3:] / 255          # see-through pixels carry no colour
    change = np.abs(np.diff(a, axis=axis)).sum(axis=-1)
    change[change < 24] = 0
    return change.sum(axis=1 - axis)


def pitch(profile: np.ndarray) -> tuple[float, float, float] | None:
    """(block size, first boundary, strength 0..1) of the repeating edges, or None.

    A grid of pitch P has a strong wave at period P and at P/2, P/3 and so on, but none at 2P, so the
    grid is the longest period that is strong.
    """
    total = profile.sum()
    longest = min(LARGEST, len(profile) / 8)
    if total <= 0 or longest <= SMALLEST:
        return None
    periods = np.arange(SMALLEST, longest, 0.02)
    at = np.arange(1, len(profile) + 1)
    waves = np.concatenate([np.exp(-2j * np.pi * at[None, :] / block[:, None]) @ profile
                            for block in np.array_split(periods, max(1, len(periods) // 500))])
    strength = np.abs(waves) / total
    best = strength.max()
    if best < LEAST:
        return None
    strong = np.flatnonzero(strength >= STRONG * best)
    # The peak of the run of strong periods that reaches furthest.
    run = [strong[-1]]
    for i in strong[::-1][1:]:
        if run[-1] - i > 1:
            break
        run.append(i)
    top = max(run, key=lambda i: strength[i])
    size = float(periods[top])
    offset = float((-np.angle(waves[top]) / (2 * np.pi) * size) % size)
    return size, offset, float(strength[top])


def straight_share(rgba: np.ndarray) -> float:
    """Of the clear edges inside the picture, the share that runs across or down rather than aslant.

    Measured on the picture as it is, and again with its noise smoothed away: smoothing rescues a
    noisy, blurred grid but rounds off small blocks, so the higher of the two counts.
    """
    colour = rgba[..., :3].astype(float)
    solid = rgba[..., 3] >= 250             # the cut-out's own rim says nothing about the drawing
    inside = solid[:-1, :-1] & solid[1:, 1:] & solid[:-1, 1:] & solid[1:, :-1]
    shares = [0.0]
    for smoothing, edge in ((0, 60), (1, 35)):
        rgb = ndimage.gaussian_filter(colour, (smoothing, smoothing, 0)) if smoothing else colour
        gx = np.sqrt(((rgb[:-1, 1:] - rgb[:-1, :-1]) ** 2).sum(axis=-1))
        gy = np.sqrt(((rgb[1:, :-1] - rgb[:-1, :-1]) ** 2).sum(axis=-1))
        clear = inside & (np.maximum(gx, gy) > edge)
        if clear.sum() >= 200:
            shares.append(float((np.minimum(gx, gy)[clear] < 0.25 * np.maximum(gx, gy)[clear]).mean()))
    return max(shares)


def local_pitch(rgba: np.ndarray) -> tuple[float, float] | None:
    """(block size, how far it stands out), from short overlapping stretches of narrow strips, where
    a grid that drifts is still regular and the drawing's own outline weighs less."""
    a = rgba.astype(float)
    a[..., :3] *= a[..., 3:] / 255
    periods = np.arange(SMALLEST, DRIFTING, 0.05)
    total = np.zeros(len(periods))
    for axis in (1, 0):
        change = np.abs(np.diff(a, axis=axis)).sum(axis=-1)
        change[change < 24] = 0
        if axis == 0:
            change = change.T
        for strip in np.array_split(change, 12):
            line = strip.sum(axis=0)
            line = np.maximum(line - ndimage.uniform_filter1d(line, 9), 0)     # keep the sharp changes
            for start in range(0, len(line) - 64, 64):
                part = line[start:start + 128]
                if (part > 0).sum() >= 8:
                    at = np.arange(len(part))
                    total += np.abs(np.exp(-2j * np.pi * at[None, :] / periods[:, None]) @ part)
    if not total.any():
        return None
    return float(periods[total.argmax()]), float(total.max() / np.median(total))


def followed(profile: np.ndarray, size: float) -> list[float]:
    """Grid lines about `size` apart, each moved to the strongest edge within reach, walking both
    ways from the clearest edge of all."""
    length = len(profile) + 1
    start = int(profile.argmax()) + 1
    lines = [float(start)]
    for way in (1, -1):
        at = float(start)
        while 0 < at + way * size * (1 - REACH) < length:
            near, far = sorted((at + way * size * (1 - REACH), at + way * size * (1 + REACH)))
            places = np.arange(max(1, int(round(near))), min(length - 1, int(round(far))) + 1)
            found = None
            if len(places):
                value = profile[places - 1] * (1 - 0.5 * np.abs(places - (at + way * size)) / size)
                if value.max() > 0.05 * profile.max():
                    found = float(places[value.argmax()])
            at = found if found is not None else at + way * size
            lines.append(at)
    lines = sorted(x for x in lines if 0 < x < length)
    if lines and lines[0] > size / 2:
        lines.insert(0, 0.0)
    if lines and length - lines[-1] > size / 2:
        lines.append(float(length))
    return lines


def _even(length: int, size: float, offset: float) -> list[float]:
    start = offset - size if offset > size / 2 else offset
    return [float(x) for x in np.arange(start, length + size / 2, size)]


def _follow(rgba: np.ndarray, size: float) -> dict:
    return {"pitch_x": size, "pitch_y": size, "drifting": True,
            "xs": followed(edges(rgba, 1), size), "ys": followed(edges(rgba, 0), size)}


def lattice(rgba: np.ndarray, size: int) -> dict:
    """An even grid known in advance: a model that paints one art pixel as size x size."""
    return {"pitch_x": float(size), "pitch_y": float(size), "drifting": False,
            "xs": [float(x) for x in range(0, rgba.shape[1] + 1, size)],
            "ys": [float(y) for y in range(0, rgba.shape[0] + 1, size)]}


def find(rgba: np.ndarray, block: float | None = None) -> dict | None:
    """The grid of a picture, or None. `block` is a block size the person gives; it is not questioned.
    Pixels are square, so both directions share one size."""
    if block:
        return _follow(rgba, float(block))
    if straight_share(rgba) < STRAIGHT:     # smooth art, however regular its few edges happen to be
        return None
    across, down = pitch(edges(rgba, 1)), pitch(edges(rgba, 0))
    if across and down and abs(across[0] - down[0]) <= 0.08 * max(across[0], down[0]):
        return {"pitch_x": across[0], "pitch_y": down[0], "drifting": False,
                "xs": _even(rgba.shape[1], across[0], across[1]), "ys": _even(rgba.shape[0], down[0], down[1])}
    local = local_pitch(rgba)
    return _follow(rgba, local[0]) if local and local[1] >= REPEATS else None


def _cells(lines: list[float], length: int) -> list[tuple[int, int]]:
    """The picture pixels in the middle of each block, without the blurred rim."""
    out = []
    for low, high in zip(lines, lines[1:]):
        if min(high, length) - max(low, 0) < (high - low) / 2:
            continue                          # mostly off the picture
        a = max(0, int(round(low + (high - low) * 0.25)))
        b = min(length, int(round(low + (high - low) * 0.75)))
        a = min(a, length - 1)
        out.append((a, max(b, a + 1)))
    return out


def snap(rgba: np.ndarray, grid: dict) -> np.ndarray:
    """One pixel per block: the median of the block's middle, solid or clear."""
    xs, ys = _cells(grid["xs"], rgba.shape[1]), _cells(grid["ys"], rgba.shape[0])
    out = np.zeros((len(ys), len(xs), 4), np.uint8)
    for j, (y0, y1) in enumerate(ys):
        for i, (x0, x1) in enumerate(xs):
            block = rgba[y0:y1, x0:x1].reshape(-1, 4)
            solid = block[block[:, 3] >= 128]
            if len(solid) * 2 >= len(block):
                out[j, i, :3] = np.median(solid[:, :3], axis=0)
                out[j, i, 3] = 255
    return out
