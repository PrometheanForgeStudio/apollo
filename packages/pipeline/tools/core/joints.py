"""Move joints of a rigged GLB without touching its mesh or its skin weights.

A joint the rigger put in the wrong place (an elbow in the forearm, a hip too high) is moved where
it belongs: its own node shifts, its children shift back so they stay where they were, and its
inverse bind matrix is rewritten so the model at rest looks exactly as before. Only the point the
skin bends around changes. Standard library only.
"""

from __future__ import annotations

import json
import math
import struct
from pathlib import Path

from tools.core import glb

LIMIT_M = 2.0       # further than this is a typing mistake, not a correction


def parse(text) -> dict[str, tuple[float, float, float]]:
    """"name=dx,dy,dz; …" in metres, in the model's own axes: x to its left, y up, z forward."""
    moves: dict[str, tuple[float, float, float]] = {}
    for part in str(text or "").split(";"):
        if not part.strip():
            continue
        name, _, values = part.rpartition("=")
        try:
            delta = tuple(float(v) for v in values.split(","))
        except ValueError:
            delta = ()
        if not name.strip() or len(delta) != 3 or not all(math.isfinite(v) and abs(v) <= LIMIT_M for v in delta):
            raise ValueError(f"joints: {part.strip()!r} is not name=dx,dy,dz in metres")
        moves[name.strip()] = delta
    if not moves:
        raise ValueError("say which joints to move (joints), for example \"forearm.L=0,0.03,0\"")
    return moves


def _to_local(world: list[float], d: tuple[float, float, float]) -> tuple[float, float, float]:
    """A world-space offset in the axes `world` (column-major 4x4) turns into world space."""
    a, b, c = world[0], world[4], world[8]
    e, f, g = world[1], world[5], world[9]
    h, i, j = world[2], world[6], world[10]
    det = a * (f * j - g * i) - b * (e * j - g * h) + c * (e * i - f * h)
    if abs(det) < 1e-12:
        raise glb.GlbError("a joint has no size (zero scale), so it cannot be moved")
    x, y, z = d
    return ((x * (f * j - g * i) - b * (y * j - g * z) + c * (y * i - f * z)) / det,
            (a * (y * j - g * z) - x * (e * j - g * h) + c * (e * z - y * h)) / det,
            (a * (f * z - y * i) - b * (e * z - y * h) + x * (e * i - f * h)) / det)


def _shift(node: dict, d: tuple[float, float, float]) -> None:
    if "matrix" in node:
        for k in range(3):
            node["matrix"][12 + k] += d[k]
    else:
        node["translation"] = [a + b for a, b in zip(node.get("translation", [0, 0, 0]), d)]


def _worlds(nodes: list[dict]) -> dict[int, list[float]]:
    children = {c for n in nodes for c in n.get("children", [])}
    identity = [1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0]
    world: dict[int, list[float]] = {}
    stack = [(i, identity) for i in range(len(nodes)) if i not in children]
    while stack:
        index, parent = stack.pop()
        if index in world:
            continue
        world[index] = glb._mat_mul(parent, glb._node_matrix(nodes[index]))
        stack.extend((c, world[index]) for c in nodes[index].get("children", []))
    return world


def positions(path) -> dict[str, list[float]]:
    """Where each joint is, in the model's own coordinates."""
    doc, _ = glb._load(path)
    world = _worlds(doc.get("nodes", []))
    return {doc["nodes"][i].get("name") or f"node{i}": world[i][12:15]
            for skin in doc.get("skins", []) for i in skin.get("joints", [])}


def move(source, target, moves: dict[str, tuple[float, float, float]]) -> None:
    """Copy a rigged GLB with each joint in `moves` shifted by its offset, the mesh unchanged."""
    doc, binary = glb._load(source)
    if doc.get("animations"):
        raise glb.GlbError("joints are moved on the rig before its motions are added, and this file has motions")
    nodes, data = doc.get("nodes", []), bytearray(binary)
    joints = {nodes[i].get("name"): i for skin in doc.get("skins", []) for i in skin.get("joints", [])}
    if not joints:
        raise glb.GlbError("the model has no skeleton")
    unknown = sorted(set(moves) - set(joints))
    if unknown:
        raise glb.GlbError(f"no joint named {', '.join(unknown)}; this rig has {', '.join(sorted(joints))}")
    for name, delta in moves.items():
        index = joints[name]
        world = _worlds(nodes)
        parent = next((i for i, n in enumerate(nodes) if index in n.get("children", [])), None)
        identity = [1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0]
        _shift(nodes[index], _to_local(world[parent] if parent is not None else identity, delta))
        back = _to_local(world[index], delta)
        for child in nodes[index].get("children", []):
            _shift(nodes[child], tuple(-v for v in back))
        done = set()
        for skin in doc.get("skins", []):
            if index not in skin.get("joints", []) or "inverseBindMatrices" not in skin:
                continue
            accessor = doc["accessors"][skin["inverseBindMatrices"]]
            view = doc["bufferViews"][accessor["bufferView"]]
            stride = view.get("byteStride") or 64
            at = view.get("byteOffset", 0) + accessor.get("byteOffset", 0) + stride * skin["joints"].index(index) + 48
            if accessor["componentType"] != 5126 or at + 12 > len(data):
                raise glb.GlbError("the skin's bind matrices cannot be rewritten")
            if at not in done:          # two skins may share one accessor
                done.add(at)
                values = struct.unpack_from("<3f", data, at)
                struct.pack_into("<3f", data, at, *(v - b for v, b in zip(values, back)))
    body = json.dumps(doc, separators=(",", ":")).encode()
    body += b" " * (-len(body) % 4)
    Path(target).write_bytes(
        struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(body) + 8 + len(data))
        + struct.pack("<I4s", len(body), b"JSON") + body
        + struct.pack("<I4s", len(data), b"BIN\0") + bytes(data))
