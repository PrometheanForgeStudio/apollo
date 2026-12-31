"""What an editor is told about the node types."""

from __future__ import annotations

from tools.core.providers import default_registry
from tools.core.workflow.catalog import NODE_TYPES
from tools.core.workflow.catalog.shared import NUMBERED


_KINDS = {str: "text", int: "number", float: "number", bool: "bool", list: "list"}


def node_types() -> dict:
    """What an editor needs to draw each node type and ask for its settings."""
    registry = default_registry()
    return {
        name: {
            "title": kind.title or "Export to the engine",
            "editor": kind.editor or None,
            "inputs": {**kind.inputs, **{name: kind.takes(name) for name in kind.wirable}},
            # What can do this node's work, its usual one first.
            "providers": sorted(
                (p.id for p in registry.for_capability(kind.capability)), key=lambda p: p != kind.provider
            )
            if kind.capability
            else [],
            "optional_inputs": [*kind.optional_inputs, *kind.wirable],
            # Ports there can be any number of: `image_1`, or `part_` with a name of `parts`.
            "many": {
                prefix: {"type": made, "numbered": suffix == NUMBERED} for prefix, (made, suffix) in kind.many.items()
            },
            "outputs": {port: made for port, (made, _) in kind.outputs.items()},
            "params": {
                p: {
                    "kind": _KINDS[t],
                    "choices": list(kind.choices.get(p, ())),
                    "default": kind.defaults.get(p),
                    "required": p in kind.required,
                    "lines": p in kind.lines,
                    # The port type a connection needs to fill it; none where it cannot.
                    "takes": kind.takes(p) if p not in kind.inputs else None,
                }
                for p, t in kind.params.items()
            },
            "value": bool(kind.value),
            # Its inputs can take a list: run once for each item, or use one.
            "lists": bool(kind.capability and not kind.pack and not kind.expand),
            "approvals": list(kind.gates),
            # Of each of these a workflow has one; so of the nodes whose name is fixed.
            "only": kind.slot or kind.stage_name or None,
        }
        for name, kind in NODE_TYPES.items()
    }
