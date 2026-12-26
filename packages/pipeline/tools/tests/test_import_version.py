"""A file worked on elsewhere (an open Blender) comes back as a new version that keeps what the old
one had: its finishes, and the notes it answers."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.core import finishes, notes
from tools.core.assets import Library
from tools.tests.test_core import BOX, BOX_IDX, make_glb

ROOT = Path(__file__).resolve().parents[2]


class ImportVersionTest(unittest.TestCase):
    def test_finishes_and_notes_survive(self):
        with tempfile.TemporaryDirectory() as folder:
            tmp = Path(folder)
            env = {**os.environ, "APOLLO_LIBRARY": str(tmp / "library"), "STUDIO_REPO_ROOT": str(tmp)}

            def run(asset, *params):
                done = subprocess.run([sys.executable, "-m", "tools", "asset", "run", asset, "--pipeline=copy-3d",
                                       "--param=engine=generic", *[f"--param={p}" for p in params]],
                                      cwd=ROOT, env=env, capture_output=True, text=True)
                self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

            source, painted = make_glb(tmp / "source.glb", BOX, BOX_IDX), tmp / "painted.glb"
            [material] = finishes.list_materials(source)
            finishes.add_finishes(source, painted, [{"name": "Red", "materials": {material: [1, 0, 0]}}])

            lib = Library(tmp / "library")
            asset = lib.create("box", engine="generic")["id"]
            run(asset, f"path={painted}")
            notes.add(lib, asset, "v0001", "wider")
            # What an export from Blender looks like: the same materials, no variants.
            run(asset, f"path={source}", "base_version=v0001", "notes=n1")

            record = lib.get_version(asset, "v0002")
            art = record["artifacts"][record["main_artifact"]]
            self.assertIn("Red", finishes.variant_names(lib.version_dir(asset, "v0002") / art["path"]))
            [note] = notes.listing(lib, asset)
            self.assertEqual((note["state"], note["changed_in"]), ("changed", "v0002"))


if __name__ == "__main__":
    unittest.main()
