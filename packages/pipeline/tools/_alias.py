"""Importing or running a module by its old name gives the module where it is now (`_moved`)."""

from __future__ import annotations

import sys
from importlib import import_module
from importlib.abc import InspectLoader, MetaPathFinder
from importlib.util import find_spec, spec_from_loader

from tools._moved import MOVED

_GONE = ("tools.core",)  # packages with nothing of their own left, only moved modules


class _Alias(MetaPathFinder, InspectLoader):
    def find_spec(self, name, path=None, target=None):
        if name in _GONE:
            return spec_from_loader(name, self, is_package=True)
        if name not in MOVED:
            return None
        return spec_from_loader(name, self, is_package=self.is_package(name))

    def is_package(self, name):
        return name in _GONE or find_spec(MOVED[name]).submodule_search_locations is not None

    def create_module(self, spec):
        if spec.name in _GONE:
            return None
        module = import_module(MOVED[spec.name])
        spec.loader_state = module.__spec__
        return module

    def exec_module(self, module):
        # Importing set the alias's spec on the module: give it its own back.
        spec = module.__spec__
        if spec.name not in _GONE:
            module.__spec__ = spec.loader_state

    def get_source(self, name):
        return None

    def get_code(self, name):
        """For `python -m` with an old name."""
        new = MOVED[name]
        return find_spec(new).loader.get_code(new)


def install() -> None:
    sys.meta_path.insert(0, _Alias())
