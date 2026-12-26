"""What an agent can learn about a model, and the gate in front of a run it asks for."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from tools.core import finishes, outputs, threemf
from tools.core.assets import Library
from tools.core.providers.blender import blender_exe
from tools.tests.test_core import BOX, BOX_IDX, make_glb

ROOT = Path(__file__).resolve().parents[2]


class AskedRunTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.lib = Library(self.tmp / "library")

    def cli(self, *args):
        env = {**os.environ, "APOLLO_LIBRARY": str(self.tmp / "library"), "STUDIO_REPO_ROOT": str(self.tmp)}
        return subprocess.run([sys.executable, "-m", "tools", *args], cwd=ROOT, env=env, capture_output=True, text=True)

    def test_nothing_runs_until_a_person_approves(self):
        model = make_glb(self.tmp / "box.glb", BOX, BOX_IDX)
        asset = self.lib.create("box", engine="generic")["id"]
        done = self.cli("asset", "run", asset, "--pipeline=copy-3d", f"--param=path={model}", "--asked-by=an agent")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        record = self.lib.get_version(asset, "v0001")
        self.assertEqual(record["status"], "awaiting-approval")
        self.assertEqual(record["artifacts"], {})

        self.cli("asset", "approve", asset, "v0001", "request", "--approve")
        self.cli("asset", "resume", asset, "v0001")
        record = self.lib.get_version(asset, "v0001")
        self.assertIn("source:mesh", record["artifacts"])
        # A file that came in is checked, and a failing check does not stop it.
        self.assertIsNotNone(record["validation"])
        self.assertEqual(record["stages"]["validate"]["status"], "completed")


@unittest.skipUnless(blender_exe(), "needs Blender")
class LookingTest(unittest.TestCase):
    def test_inspect_and_closeups(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            lib = Library(tmp / "library")
            asset = lib.create("box")["id"]
            version = lib.new_version(asset, "copy-3d", {})["version"]
            stage = lib.version_dir(asset, version) / "stages" / "source"
            stage.mkdir(parents=True)
            make_glb(stage / "mesh.glb", BOX, BOX_IDX)
            record = lib.get_version(asset, version)
            record["main_artifact"] = "source:mesh"
            record["artifacts"]["source:mesh"] = {"kind": "mesh.glb", "path": "stages/source/mesh.glb"}
            lib.save_version(record)

            report = outputs.check(lib, asset, version, "inspect")["report"]
            self.assertEqual(report["total"]["triangles"], len(BOX_IDX) // 3)
            self.assertEqual(report["armatures"], [])
            self.assertEqual(len(report["objects"]), 1)

            made = outputs.check(lib, asset, version, "closeups", options={"views": ["under"], "mode": "matcap"})
            self.assertEqual(len(made["images"]), 1, json.dumps(made))
            with self.assertRaisesRegex(ValueError, "views are"):
                outputs.check(lib, asset, version, "closeups", options={"views": ["sideways"]})


class CarryAndPartsTest(unittest.TestCase):
    def test_finishes_survive_and_parts_stay_apart(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            plain = make_glb(tmp / "plain.glb", BOX, BOX_IDX)
            data = plain.read_bytes()
            length = int.from_bytes(data[12:16], "little")
            doc = json.loads(data[20:20 + length])
            doc["materials"] = [{"name": "Paint"}]
            doc["meshes"][0]["primitives"][0]["material"] = 0
            body = json.dumps(doc).encode()
            body += b" " * (-len(body) % 4)
            rest = data[20 + length:]
            plain.write_bytes(data[:8] + (20 + len(body) + len(rest)).to_bytes(4, "little")
                              + len(body).to_bytes(4, "little") + data[16:20] + body + rest)

            finished = tmp / "finished.glb"
            finishes.add_finishes(plain, finished, [{"name": "Red", "materials": {"Paint": [0.8, 0.1, 0.1]}}])
            changed = tmp / "changed.glb"
            changed.write_bytes(plain.read_bytes())    # as an export that knows no variants writes it
            self.assertEqual(finishes.carry_over(finished, changed), [])
            [kept] = finishes.read_finishes(changed)
            self.assertEqual(kept["name"], "Red")
            self.assertAlmostEqual(kept["materials"]["Paint"][0], 0.8, places=3)

            threemf.glb_to_stl_parts(changed, tmp / "parts.zip")
            with zipfile.ZipFile(tmp / "parts.zip") as z:
                self.assertEqual(len(z.namelist()), 1)


ANIMATED = """
import bpy, sys
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add()
cube = bpy.context.object
for frame, x in ((1, 0.0), (10, 2.0)):
    cube.location.x = x
    cube.keyframe_insert("location", frame=frame)
cube.animation_data.action.name = "slide"
bpy.ops.export_scene.gltf(filepath=sys.argv[-1], export_format="GLB")
"""


@unittest.skipUnless(blender_exe(), "needs Blender")
class FramesAndCropTest(unittest.TestCase):
    def test_clip_frames_and_reference_crop(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            lib = Library(tmp / "library")
            asset = lib.create("cube")["id"]
            version = lib.new_version(asset, "copy-3d", {})["version"]
            stage = lib.version_dir(asset, version) / "stages" / "source"
            stage.mkdir(parents=True)
            script = tmp / "make.py"
            script.write_text(ANIMATED)
            subprocess.run([blender_exe(), "-b", "--factory-startup", "--python-exit-code", "1", "--python",
                            str(script), "--", str(stage / "mesh.glb")], check=True, capture_output=True)
            record = lib.get_version(asset, version)
            record["main_artifact"] = "source:mesh"
            record["artifacts"]["source:mesh"] = {"kind": "mesh.glb", "path": "stages/source/mesh.glb"}
            lib.save_version(record)

            made = outputs.check(lib, asset, version, "frames", options={"frames": 3, "views": ["front"]})
            self.assertEqual((made["report"]["clip"], len(made["report"]["frames"]), len(made["images"])),
                             ("slide", 3, 1))
            outputs.set_reference(lib, asset, Path(made["images"][0]))
            motion = outputs.check(lib, asset, version, "motion")["report"]["slide"]
            self.assertEqual((motion["furthest_travel_m"], motion["loop_seam_m"]), (2.0, 2.0))
            with self.assertRaisesRegex(ValueError, "slide"):
                outputs.check(lib, asset, version, "frames", options={"clip": "fly"})

            packed = outputs.bundle(lib, asset, version, ["usdz", "stl-parts", "blend"])
            self.assertEqual(len(packed["files"]), 3)
            seen = outputs.look_at_reference(lib, asset, [0, 0, 0.5, 1])
            self.assertEqual(seen["report"]["crop_px"][2], seen["report"]["picture_px"][0] // 2)
            self.assertTrue(seen["report"]["colours"])
            with self.assertRaisesRegex(ValueError, "crop is"):
                outputs.look_at_reference(lib, asset, [0.5, 0, 0.2, 1])


if __name__ == "__main__":
    unittest.main()
