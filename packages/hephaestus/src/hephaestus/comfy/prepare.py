"""Putting a run's prompt, seed, pictures and settings into a ComfyUI workflow's inputs.

An input is named `<node id>.<input>`, as the API export writes them.
"""

from __future__ import annotations

import copy
import json

SEEDS = ("seed", "noise_seed")


def _set(nodes: dict, target: str, value: object) -> None:
    nid, dot, name = target.strip().rpartition(".")
    inputs = nodes.get(nid, {}).get("inputs") if dot else None
    if inputs is None or name not in inputs:
        raise ValueError(f"the workflow has no input {target.strip()!r} (write <node id>.<input>)")
    if isinstance(inputs[name], list):
        raise ValueError(f"{target.strip()} is connected to another node, so it cannot be set")
    inputs[name] = value


def _written(text: str) -> object:
    """A value of a settings line: JSON when it is, else the text itself."""
    try:
        value = json.loads(text)
    except ValueError:
        return text
    return value if isinstance(value, (str, int, float, bool)) else text


def prepare(nodes: dict, params: dict, pictures: list[str]) -> dict:
    """The workflow to send. `pictures` are the names ComfyUI gave the uploaded ones, in order."""
    nodes = copy.deepcopy(nodes)
    for name in ("prompt", "negative"):
        text, target = params.get(name) or "", (params.get(f"{name}_to") or "").strip()
        if text and not target:
            raise ValueError(f"say which input takes the {name}: set {name}_to to <node id>.<input>")
        if text:
            _set(nodes, target, text)
    seed = params.get("seed")
    if seed is not None:
        targets = [t for t in (params.get("seed_to") or "").split(",") if t.strip()]
        targets = targets or [f"{nid}.{name}" for nid, node in nodes.items() for name in SEEDS
                              if isinstance(node["inputs"].get(name), int)]
        for target in targets:
            _set(nodes, target, int(seed))
    places = [t for t in (params.get("images_to") or "").split(",") if t.strip()]
    if len(places) != len(pictures):
        raise ValueError(f"{len(pictures)} pictures are connected and images_to names {len(places)} inputs")
    for target, picture in zip(places, pictures):
        _set(nodes, target, picture)
    for line in (params.get("settings") or "").splitlines():
        if not line.strip():
            continue
        target, equals, value = line.partition("=")
        if not equals:
            raise ValueError(f"write a setting as <node id>.<input> = value, not {line.strip()!r}")
        _set(nodes, target, _written(value.strip()))
    return nodes
