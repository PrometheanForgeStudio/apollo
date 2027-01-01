"""Importing this makes the engine importable when no plugin has brought it: from the checkout
`scripts/engine.py` makes, or the one in `APOLLO_ENGINE`. Standard library only: the command
line uses it too.

Import it after the plugins are on the path, never before: the app refuses a plugin whose
package Python already has."""

import os
import sys
from importlib.util import find_spec
from pathlib import Path

if not find_spec("hephaestus"):
    _root = Path(__file__).resolve().parents[4]
    _folder = Path(os.environ.get("APOLLO_ENGINE") or _root / ".engine/hephaestus")
    if _folder.is_dir():
        sys.path.append(str(_folder.resolve()))
