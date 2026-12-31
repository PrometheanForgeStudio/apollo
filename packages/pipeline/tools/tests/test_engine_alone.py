"""The engine works with nothing of the other projects installed, and `muse` with no game code
(ADR 0013).

`test_project_boundaries` reads the imports; this one runs them, with only the packages of that
level on the path."""

import subprocess
import sys
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent

PROBE = """
import importlib, sys
from pathlib import Path

level, tests = sys.argv[1], Path(sys.argv[2])
wanted = {"engine": ("hephaestus",), "muse": ("hephaestus", "muse")}[level]
sources = [tests.parents[2] / name / "src" for name in wanted]
# each level's test profile is beside that package's tests
sys.path[:0] = [str(source) for source in sources] + [str(source.parent / "tests") for source in sources]

from hephaestus import profile
profile.use(f"{level}_profile", name="bare")

# Scripts for Blender or a model's own Python, run by path and never imported by the app.
SCRIPTS = {"blender_scripts", "blender_helpers", "kiln", "runtime"}
# A model's folder holds its scripts too; the app imports only these.
OWN = {"__init__", "provider", "component", "install", "install_linux", "shape_patch", "klein", "segment"}


def script(parts):
    return SCRIPTS & set(parts[:-1]) or ("models" in parts[:-2] and parts[-1] not in OWN
                                         and not parts[-1].endswith("_provider")) or parts[-2:] == ["models", "views"]
failed = {}
for source in sources:
    for path in sorted(source.rglob("*.py")):
        parts = list(path.relative_to(source).with_suffix("").parts)
        if "__main__" in parts or script(parts):
            continue
        module = ".".join(parts[:-1] if parts[-1] == "__init__" else parts)
        try:
            importlib.import_module(module)
        except ImportError as e:
            failed.setdefault(str(e), []).append(module)
for reason, modules in failed.items():
    print(f"{reason}  <- {', '.join(modules[:4])} ({len(modules)})")
"""


class StandsAlone(unittest.TestCase):
    def check(self, level: str):
        # -I: nothing from PYTHONPATH or the working folder, so a higher package is really absent.
        done = subprocess.run([sys.executable, "-I", "-B", "-c", PROBE, level, str(TESTS)], capture_output=True,
                              text=True)
        self.assertEqual("", done.stdout + done.stderr, done.stdout + done.stderr)

    def test_every_engine_module_imports(self):
        self.check("engine")

    def test_every_muse_module_imports(self):
        self.check("muse")


if __name__ == "__main__":
    unittest.main()
