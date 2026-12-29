"""Copies of a GLB with its JSON changed; the binary data is carried over byte for byte."""

from __future__ import annotations

import math

from tools.core.glb.container import load, split_json, write_json


def rename_nodes(source, target, names: dict, kind: str = "nodes") -> int:
    """Copy a GLB with its nodes (or `kind="animations"`) renamed by `names`. Returns how many changed."""
    doc, rest = split_json(source)
    changed = 0
    for node in doc.get(kind, []):
        new = names.get(node.get("name"))
        if new:
            node["name"], changed = new, changed + 1
    write_json(target, doc, rest)
    return changed


def drop_animations(source, target, names: list) -> int:
    """Copy a GLB without the animations of those names. Returns how many went."""
    doc, rest = split_json(source)
    had = doc.get("animations", [])
    kept = [a for a in had if a.get("name") not in names]
    if kept:
        doc["animations"] = kept
    else:
        doc.pop("animations", None)
    write_json(target, doc, rest)
    return len(had) - len(kept)


def turn(source, target, degrees: float) -> None:
    """Copy a GLB with everything in it turned about the up axis, under one new node."""
    doc, rest = split_json(source)
    half = math.radians(degrees) / 2
    nodes = doc.setdefault("nodes", [])
    for scene in doc.get("scenes", []):
        nodes.append({"name": "Facing", "rotation": [0.0, math.sin(half), 0.0, math.cos(half)],
                      "children": scene.get("nodes", [])})
        scene["nodes"] = [len(nodes) - 1]
    write_json(target, doc, rest)


def rigid_parts(path) -> list[str]:
    """Meshes hung off a bone without skin weights (eyes, props): tools that read weights lose them."""
    nodes = (doc := load(path)[0]).get("nodes", [])
    joints = {j for skin in doc.get("skins", []) for j in skin.get("joints", [])}
    return [str(nodes[c].get("name")) for j in joints for c in nodes[j].get("children", []) if "mesh" in nodes[c]]
