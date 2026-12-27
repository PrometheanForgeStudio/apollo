"""Build scripts: kept with the asset, run in a background Blender, one going on from the last."""

import tempfile
import unittest
from pathlib import Path

from tools.core import build_scripts
from tools.core.assets import Library
from tools.core.providers.blender import blender_exe


@unittest.skipUnless(blender_exe(), "Blender is not installed")
class BuildScripts(unittest.TestCase):
    def test_runs_go_on_from_each_other_and_a_failure_changes_nothing(self):
        with tempfile.TemporaryDirectory() as folder:
            library = Library(Path(folder))
            asset = library.create("Crate")["id"]

            def run(name, code, **more):
                return build_scripts.run(library, asset, name, code, look=False, **more)

            first = run("Box!", "bpy.ops.mesh.primitive_cube_add()\nresult = 1")
            self.assertEqual((first["result"], Path(first["script"]).name), (1, "001-box.py"))
            with self.assertRaisesRegex(ValueError, "boom"):
                run("bad", "common.mesh_objects()[0].scale.x = 5\nraise ValueError('boom')")
            scripts = library.asset_dir(asset) / "scripts"
            self.assertTrue((scripts / "002-bad.failed.py").is_file())
            self.assertEqual(run("look", "pass")["scene"]["size_m"], [2.0, 2.0, 2.0])
            self.assertEqual(run("again", "pass", start="new")["scene"]["objects"], [])


if __name__ == "__main__":
    unittest.main()
