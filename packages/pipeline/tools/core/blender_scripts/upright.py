"""Stand a tilted prop upright. Imported by process_mesh.py.

Image-to-3D models come out in the frame of the camera that took the picture, so a photo taken
from above gives a leaning model. A prop that stands straight fits the smallest box: search the
tilts for that box. The heading about the vertical is left alone.
"""

import math

import numpy as np
from mathutils import Matrix

LIMIT = 40.0       # degrees each way; a prop further over than this is left as it is
MIN_GAIN = 0.03    # the box has to shrink by this share, or the model is not clearly leaning
DIRECTIONS = 2000  # the outermost points are kept: only they decide the box
YAWS = np.radians(np.arange(0.0, 90.0, 5.0))  # so a box standing at an angle is not tipped over


def _outline(points: np.ndarray) -> np.ndarray:
    """The points furthest out along evenly spread directions: enough of the hull."""
    i = np.arange(DIRECTIONS)
    z = 1 - 2 * (i + 0.5) / DIRECTIONS
    angle = i * math.pi * (3 - math.sqrt(5))
    ring = np.sqrt(1 - z * z)
    directions = np.stack([ring * np.cos(angle), ring * np.sin(angle), z], axis=1)
    keep: set[int] = set()
    for chunk in np.array_split(directions, 40):
        keep.update(np.argmax(points @ chunk.T, axis=0).tolist())
    return points[sorted(keep)]


def _rotation(x: float, y: float) -> np.ndarray:
    """About X, then about Y (degrees)."""
    a, b = math.radians(x), math.radians(y)
    rx = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    ry = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    return ry @ rx


def _volume(points: np.ndarray, x: float, y: float) -> float:
    """The smallest box around the tilted points, whatever way it faces."""
    turned = points @ _rotation(x, y).T
    cos, sin = np.cos(YAWS), np.sin(YAWS)
    u = np.outer(turned[:, 0], cos) - np.outer(turned[:, 1], sin)
    v = np.outer(turned[:, 0], sin) + np.outer(turned[:, 1], cos)
    return float(np.ptp(turned[:, 2]) * (np.ptp(u, axis=0) * np.ptp(v, axis=0)).min())


def find_tilt(points: np.ndarray) -> tuple[float, float] | None:
    """The (x, y) degrees that stand the points upright, or None to leave them."""
    outline = _outline(points)

    def best(xs, ys):
        return min((_volume(outline, x, y), abs(x) + abs(y), x, y) for x in xs for y in ys)

    coarse = np.arange(-LIMIT, LIMIT + 1, 2.5)
    _, _, x, y = best(coarse, coarse)
    fine = np.arange(-2.5, 2.6, 0.25)
    volume, _, x, y = best(x + fine, y + fine)
    if max(abs(x), abs(y)) >= LIMIT or volume > _volume(outline, 0, 0) * (1 - MIN_GAIN):
        return None
    return float(x), float(y)


def stand_up(objs) -> float | None:
    """Tilt the meshes upright together. Returns how many degrees they turned, or None."""
    points = []
    for obj in objs:
        co = np.empty(len(obj.data.vertices) * 3, dtype=np.float32)
        obj.data.vertices.foreach_get("co", co)
        points.append(co.reshape(-1, 3))
    found = find_tilt(np.concatenate(points).astype(float))
    if found is None:
        return None
    rotation = _rotation(*found)
    matrix = Matrix(rotation.tolist()).to_4x4()
    for obj in objs:  # transforms are already applied, so mesh space is world space
        obj.data.transform(matrix)
        obj.data.update()
    return math.degrees(math.acos(min(1.0, max(-1.0, float(rotation[2, 2])))))
