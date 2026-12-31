"""Build scripts: kept with the asset, run in a background Blender, one going on from the last."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from muse import build_scripts
from hephaestus import sandbox
from hephaestus.assets import Library
from muse.providers.blender import blender_exe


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

    @unittest.skipUnless(sandbox.available(), "no sandbox on this system")
    def test_a_script_cannot_read_or_send_what_is_not_its_own(self):
        import socket
        with tempfile.TemporaryDirectory() as folder, socket.create_server(("127.0.0.1", 0)) as server:
            library = Library(Path(folder) / "library")
            asset = library.create("Crate")["id"]
            secret = Path(folder) / "secret"
            secret.write_text("hidden")
            host, port = server.getsockname()
            for name, code in (
                ("read", f"open({str(secret)!r}).read()"),
                ("write", f"open({str(secret)!r}, 'w').write('gone')"),
                ("connect", f"import socket; socket.create_connection(({host!r}, {port}), 2)"),
                ("link", f"import os; os.symlink({str(secret)!r}, 'look/views.png')"),
                ("rewrite", "import pathlib; next(pathlib.Path('.').glob('001-*.py')).write_text('x')"),
            ):
                with self.subTest(name), self.assertRaisesRegex(ValueError, "Error"):
                    build_scripts.run(library, asset, name, code, look=False)
            self.assertEqual(secret.read_text(), "hidden")
            # The one place outside the model's folder: where a finished model is handed over.
            project = Path(folder) / "game"
            project.mkdir()
            out = project / "apollo" / "incoming" / "crate.glb"
            with mock.patch.dict(os.environ, {"STUDIO_REPO_ROOT": str(project)}):
                build_scripts.run(library, asset, "export", "bpy.ops.mesh.primitive_cube_add()\n"
                                  f"bpy.ops.export_scene.gltf(filepath={str(out)!r})", look=False)
            self.assertTrue(out.is_file())


if __name__ == "__main__":
    unittest.main()
