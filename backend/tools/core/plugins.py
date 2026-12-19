"""Third-party providers, loaded only when the user lists them. See docs/PLUGIN_SDK.md.

A plugin is Python code that runs with the user's permissions, so nothing is discovered or
loaded automatically: `APOLLO_PLUGINS` names each provider as `module:Class` (comma-separated),
and the module must already be importable (installed in the backend's Python, or on PYTHONPATH).
"""

from __future__ import annotations

import importlib
import os
import sys


def load_plugins(registry) -> list[str]:
    loaded, spec = [], os.environ.get("APOLLO_PLUGINS", "").strip()
    for item in filter(None, (s.strip() for s in spec.split(","))):
        module_name, _, class_name = item.partition(":")
        try:
            cls = getattr(importlib.import_module(module_name), class_name)
            registry.register(cls())
            loaded.append(item)
        except Exception as e:  # a broken plugin must not take the studio down
            print(f"plugin {item} not loaded: {e}", file=sys.stderr)
    return loaded
