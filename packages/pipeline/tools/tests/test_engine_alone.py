"""`muse` works with the engine and no game code (ADR 0013). The engine is tested alone in its own
repository.

`test_project_boundaries` reads the imports; this one runs them, with only `muse` and the
engine on the path."""

import os
import subprocess
import sys
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent

PROBE = """
import importlib, sys
from pathlib import Path

tests, engine = Path(sys.argv[1]), sys.argv[2]
muse = tests.parents[2] / "muse"
# the test profile is beside the package's tests
sys.path[:0] = [str(muse / "src"), engine, str(muse / "tests")]

from hephaestus import profile
profile.use("muse_profile", name="bare")

# Scripts for Blender or a model's own Python, run by path and never imported by the app.
SCRIPTS = {"blender_scripts", "blender_helpers", "kiln", "runtime"}
# A model's folder holds its scripts too; the app imports only these.
OWN = {"__init__", "provider", "component", "install", "install_linux", "shape_patch", "klein", "segment"}


def script(parts):
    return SCRIPTS & set(parts[:-1]) or ("models" in parts[:-2] and parts[-1] not in OWN
                                         and not parts[-1].endswith("_provider")) or parts[-2:] == ["models", "views"]
failed = {}
for source in (muse / "src",):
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
    def test_every_muse_module_imports(self):
        engine = os.environ.get("APOLLO_ENGINE") or str(TESTS.parents[3] / ".engine/hephaestus")
        # -I: nothing from PYTHONPATH or the working folder, so a higher package is really absent.
        done = subprocess.run([sys.executable, "-I", "-B", "-c", PROBE, str(TESTS), engine],
                              capture_output=True, text=True)
        self.assertEqual("", done.stdout + done.stderr, done.stdout + done.stderr)


if __name__ == "__main__":
    unittest.main()
