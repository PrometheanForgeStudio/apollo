"""What the person added as node types: custom node packs and ComfyUI workflows, and the grouping of nodes that share memory."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from hephaestus import comfy
from hephaestus import nodes as nodepacks
from hephaestus.nodes import grouping
from hephaestus.pipeline import PlanError
from hephaestus.workflow.registry import NODE_TYPES
from hephaestus.workflow.node_type import CUSTOM, NodeType


def register_packs(packs) -> None:
    """The node types of these packs, `custom.<pack>.<Class>`, in place of any registered before."""
    for name in [n for n in NODE_TYPES if n.startswith(CUSTOM)]:
        del NODE_TYPES[name]
    for pack in packs:
        for node in pack.nodes.values():
            NODE_TYPES[f"{CUSTOM}{pack.name}.{node.name}"] = NodeType(
                "nodes.run",
                "node-worker",
                inputs=dict(node.inputs),
                optional_inputs=node.optional,
                outputs={port: (kind, port) for port, kind in node.outputs},
                params=dict(node.params),
                defaults=dict(node.defaults),
                title=node.title,
                marks="generated",
                pack=pack.name,
                choices=node.choices,
                limits=node.limits,
                lines=node.lines,
            )


def is_file(kind: str) -> bool:
    return kind in nodepacks.FILE_TYPES.values()


def load_packs(project: Path | None) -> None:
    """Find the project's node packs and register their node types."""
    nodepacks.load(project)
    register_packs(nodepacks.PACKS.values())
    comfy.load(project)
    for name, kind in list(NODE_TYPES.items()):
        if kind.offers:
            NODE_TYPES[name] = replace(kind, choices=kind.offers())


def groups(nodes: dict[str, dict], wires: dict, order: list[str]) -> list[list[str]]:
    """The stages to make, each the nodes it runs (`nodes.grouping`)."""

    def kind(nid: str) -> NodeType:
        return NODE_TYPES[nodes[nid]["type"]]

    try:
        return grouping.groups(
            order,
            wires,
            lambda nid, port: bool(kind(nid).pack) and not is_file(kind(nid).outputs[port][0]),
            lambda nid: bool(kind(nid).pack),
        )
    except ValueError as e:
        raise PlanError(str(e)) from None


def stages_of(nodes: dict[str, dict], wires: dict, order: list[str]) -> dict[str, str]:
    """{node: the id of the stage that runs it}: a group is called after its first node."""
    return {nid: members[0] for members in groups(nodes, wires, order) for nid in members}
