"""The engine works with nothing of the other projects installed, and `muse` with no game code
(ADR 0013).

`test_project_boundaries` reads the imports; this one runs them, with every module of a higher
project made impossible to import, so that a package's `__init__` cannot bring one in unnoticed."""

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

PROBE = """
import importlib, sys, traceback
from pathlib import Path
from tools.tests.test_project_boundaries import PACKAGE, project

level = sys.argv[1]
wanted = {"engine": ("engine",), "muse": ("engine", "muse")}[level]
# Scripts for Blender or a model's own Python, run by path and never imported by the app.
SCRIPTS = {"ai_scripts", "blender_scripts", "blender_helpers", "kiln", "runtime"}
found = []
for path in sorted(PACKAGE.rglob("*.py")):
    parts = list(path.relative_to(PACKAGE).with_suffix("").parts)
    if parts[0] != "tests" and "__main__" not in parts and not SCRIPTS & set(parts[:-1]):
        module = ".".join(["tools", *(parts[:-1] if parts[-1] == "__init__" else parts)])
        if module != "tools" and project(module) in wanted:
            found.append(module)

class Absent:
    def find_spec(self, name, path=None, target=None):
        if name.startswith("tools.") and not name.startswith("tools.tests") and name != "tools.core" and project(name) not in wanted:
            raise ImportError("not installed: " + name)

for name in [n for n in sys.modules if n.startswith("tools.") and not n.startswith("tools.tests")]:
    del sys.modules[name]
sys.meta_path.insert(0, Absent())
from tools.core import profile
profile.use(f"tools.tests.{level}_profile", name="bare")
failed = {}
for module in found:
    try:
        importlib.import_module(module)
    except ImportError as e:
        failed.setdefault(str(e), []).append(module)
for reason, modules in failed.items():
    print(f"{reason}  <- {', '.join(modules[:4])} ({len(modules)})")
"""


class StandsAlone(unittest.TestCase):
    def check(self, level: str):
        done = subprocess.run([sys.executable, "-B", "-c", PROBE, level], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual("", done.stdout + done.stderr, done.stdout + done.stderr)

    def test_every_engine_module_imports(self):
        self.check("engine")

    def test_every_muse_module_imports(self):
        self.check("muse")


if __name__ == "__main__":
    unittest.main()
