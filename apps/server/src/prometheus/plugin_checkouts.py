"""Importing this makes the engine (`hephaestus`) and `muse` importable when no plugin has
brought them: from the checkouts `scripts/plugins.py` makes, or the ones in `APOLLO_ENGINE` and
`APOLLO_MUSE`. Standard library only: the command line uses it too.

Import it after the plugins are on the path, never before: the app refuses a plugin whose
package Python already has."""

import os
import sys
from importlib.util import find_spec
from pathlib import Path

_CHECKOUTS = Path(__file__).resolve().parents[4] / ".plugins"

for _package, _variable in (("hephaestus", "APOLLO_ENGINE"), ("muse", "APOLLO_MUSE")):
    if not find_spec(_package):
        _folder = Path(os.environ.get(_variable) or _CHECKOUTS / _package)
        if (_folder / "server").is_dir():  # a checkout from before the standard has no server/
            _folder /= "server"
        if _folder.is_dir():
            sys.path.append(str(_folder.resolve()))
