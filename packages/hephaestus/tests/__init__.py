"""Tests of the engine alone: only its package is on the path, with a bare app.

`cd packages/hephaestus && python3 -m unittest discover -s tests -t .`"""

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(_HERE.parents[1] / name / "src") for name in ("hephaestus",)] + [str(_HERE)]

from hephaestus import profile  # noqa: E402

profile.use("engine_profile", name="apollo")  # the name tests and their files use
