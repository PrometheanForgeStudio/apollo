"""The node types there are: what the app's catalogs define, and the custom nodes of `packs`.

A catalog is a module with `NODE_TYPES`; the app's profile names them. It is filled on import."""

from __future__ import annotations

from importlib import import_module

from hephaestus import profile
from hephaestus.workflow.node_type import NodeType

NODE_TYPES: dict[str, NodeType] = {}
for _catalog in profile.current().node_catalogs:
    NODE_TYPES.update(import_module(_catalog).NODE_TYPES)
