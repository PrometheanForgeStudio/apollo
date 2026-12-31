"""The node types only a game studio has, their modules beside the others in `catalog/`."""

from __future__ import annotations

from importlib import import_module

_MODULES = ("engine.export", "godot.load_resource")

NODE_TYPES = {}
for _name in _MODULES:
    _module = import_module(f"apollo_games.workflow.catalog.{_name}")
    NODE_TYPES[_module.TYPE] = _module.NODE
