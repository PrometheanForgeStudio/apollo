"""Value nodes: what they give is worked out before the run and written into the settings it is
connected to. They are no stages.
"""

from __future__ import annotations

from typing import Callable

from tools.core.workflow.registry import NODE_TYPES


def split(nodes: dict, wires: dict, order: list[str]) -> tuple[dict, dict, list[str], dict]:
    """The nodes that are stages, with their wires and order; and `{node: {setting: (node, port)}}`
    for the settings that a connection fills."""
    types = {nid: NODE_TYPES[node["type"]] for nid, node in nodes.items()}
    # Only a value node's wire: text made during the run stays a connection between stages.
    fed = {nid: {name: wire for name, wire in wires[nid].items() if types[wire[0]].value} for nid in nodes}
    staged = [nid for nid in order if not types[nid].value]
    rest = {nid: {p: w for p, w in wires[nid].items() if p not in fed[nid]} for nid in staged}
    return {nid: nodes[nid] for nid in staged}, rest, staged, fed


def work_out(nodes: dict, order: list[str], fed: dict, settings: Callable[[dict], dict]) -> dict:
    """`{(node, port): value}` of every value node. `settings(node)` is its own settings for this run."""
    made: dict[tuple[str, str], object] = {}
    for nid in order:
        kind = NODE_TYPES[nodes[nid]["type"]]
        if not kind.value:
            continue
        values = {**kind.defaults, **settings(nodes[nid]), **filled(fed, made, nid)}
        try:
            made.update({(nid, port): value for port, value in kind.value(values).items()})
        except ValueError as e:
            raise ValueError(f"node {nid}: {e}") from None
    return made


def filled(fed: dict, made: dict, nid: str) -> dict:
    """What the connections put into a node's settings."""
    return {name: made[wire] for name, wire in fed.get(nid, {}).items()}


def around(written: object, wired: str) -> str:
    """What a wire gives a prose setting goes where the written text says `{}`, or after it."""
    text = str(written or "")
    return text.replace("{}", wired) if "{}" in text else f"{text}\n\n{wired}" if text else wired
