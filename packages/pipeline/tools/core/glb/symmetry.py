"""Which way a model faces, judged by how well it mirrors itself."""

from __future__ import annotations

import math

from tools.core.glb.container import load
from tools.core.glb.geometry import mat_mul, node_matrix, transform
from tools.core.glb.report import GlbReport, accessor_view


def _points(path, limit: int) -> list[tuple[float, float, float]]:
    """About `limit` of the vertices, evenly picked, where their nodes put them."""
    doc, binary = load(path)
    nodes = doc.get("nodes", [])
    placed: list[tuple[list[float], int]] = []

    def walk(index: int, parent: list[float] | None) -> None:
        own = node_matrix(nodes[index])
        matrix = mat_mul(parent, own) if parent else own
        if "mesh" in nodes[index]:
            placed.append((matrix, nodes[index]["mesh"]))
        for child in nodes[index].get("children", []):
            walk(child, matrix)

    for scene in doc.get("scenes", []):
        for root in scene.get("nodes", []):
            walk(root, None)
    parts = [(matrix, primitive["attributes"]["POSITION"]) for matrix, mesh in placed
             for primitive in doc["meshes"][mesh].get("primitives", []) if "POSITION" in primitive.get("attributes", {})]
    total = sum(doc["accessors"][i]["count"] for _, i in parts)
    step = max(1, total // limit)
    out = []
    for matrix, index in parts:
        _, values = accessor_view(doc, binary, index, GlbReport(str(path), 0, None, None))
        if values is not None:
            out += [transform(matrix, (values[i], values[i + 1], values[i + 2]))
                    for i in range(0, len(values), 3 * step)]
    return out


def symmetry_yaw(path, degrees: float = 0.0, reach: int = 30) -> float:
    """The extra turn about the up axis, within `reach` degrees of `degrees`, that best makes the model
    its own mirror image left to right. 0 when nothing is clearly better than not turning."""
    points = _points(path, 20000)
    if len(points) < 100:
        return 0.0
    cell = max(max(p[k] for p in points) - min(p[k] for p in points) for k in range(3)) / 40 or 1.0

    def score(extra: float) -> float:
        angle = math.radians(degrees + extra)
        c, s = math.cos(angle), math.sin(angle)
        turned = [(x * c + z * s, y, z * c - x * s) for x, y, z in points]
        middle = sum(p[0] for p in turned) / len(turned)
        filled = {(math.floor((x - middle) / cell), math.floor(y / cell), math.floor(z / cell)) for x, y, z in turned}
        sample = turned[::max(1, len(turned) // 3000)]
        hits = sum((math.floor((middle - x) / cell), math.floor(y / cell), math.floor(z / cell)) in filled
                   for x, y, z in sample)
        return hits / len(sample)

    scores = {extra: score(extra) for extra in range(-reach, reach + 1)}
    best = max(scores, key=lambda a: (scores[a], -abs(a)))
    return float(best) if scores[best] > scores[0] + 0.02 else 0.0
