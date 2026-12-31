"""Tests of `muse` with no game code: an app with no game engine.

`cd packages/muse && python3 -m unittest discover -s tests -t .`"""

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(_HERE.parents[1] / name / "src") for name in ("hephaestus", "muse")] + [str(_HERE)]

from hephaestus import profile  # noqa: E402

profile.use("muse_profile", name="apollo")  # the name tests and their files use
