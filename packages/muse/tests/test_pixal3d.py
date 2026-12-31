"""Pixal3D provider and engine setup, without the engine or any weights."""

from __future__ import annotations

import json
import os
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

from muse import pipelines
from hephaestus import procs
from muse import glb as glb_reader
from muse.models.pixal3d import install as setup
from muse.models.pixal3d import shape_patch as pixal3d_shape_patch
from muse.models.trellis.provider import Trellis
from hephaestus.providers import StageContext, default_registry
from muse.providers.blender import BlenderLods, BlenderProcedural, BlenderProcessor, BlenderProps
from muse.models.pixal3d.provider import Pixal3D, face_front, has_alpha


def png(colour_type: int) -> bytes:
    """A 1x1 PNG: colour type 2 is RGB, 6 is RGBA."""
    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    pixel = b"\x00" + b"\xff" * (3 if colour_type == 2 else 4)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, colour_type, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(pixel)) + chunk(b"IEND", b""))


def glb(gltf: dict, binary: bytes = b"\x01\x02\x03\x04") -> bytes:
    body = json.dumps(gltf).encode()
    body += b" " * (-len(body) % 4)
    rest = struct.pack("<I4s", len(binary), b"BIN\x00") + binary
    return struct.pack("<4sIII4s", b"glTF", 2, 20 + len(body) + len(rest), len(body), b"JSON") + body + rest


class Pixal3DTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def test_alpha_is_read_from_the_png_header(self):
        for colour_type, expected in ((2, False), (6, True)):
            path = self.tmp / f"{colour_type}.png"
            path.write_bytes(png(colour_type))
            self.assertIs(has_alpha(path), expected)

    def test_front_turn_wraps_the_scene_and_keeps_the_binary(self):
        path = self.tmp / "m.glb"
        path.write_bytes(glb({"scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0}]}))
        face_front(path)
        data = path.read_bytes()
        length = struct.unpack_from("<I", data, 12)[0]
        gltf = json.loads(data[20:20 + length])
        self.assertEqual(gltf["scenes"][0]["nodes"], [1])
        self.assertEqual(gltf["nodes"][1], {"name": "front", "rotation": [0, 1, 0, 0], "children": [0]})
        self.assertEqual(struct.unpack_from("<I", data, 8)[0], len(data))
        self.assertTrue(data.endswith(b"\x01\x02\x03\x04"))

    def test_step_patch_applies_once(self):
        source = setup._SIGNATURE + setup._PARAMS
        patched = setup.patch_steps(source)
        self.assertIn("PIXAL3D_STEPS", patched)
        self.assertEqual(setup.patch_steps(patched), patched)
        with self.assertRaises(RuntimeError):
            setup.patch_steps("int main() {}")

    def test_shape_patch_applies_once_or_not_at_all(self):
        source = pixal3d_shape_patch.INCLUDE_ANCHOR + "".join(anchor for _, anchor, _ in pixal3d_shape_patch.EDITS)
        patched = pixal3d_shape_patch.apply(source)
        self.assertIn("PIXAL3D_LOAD_SHAPE", patched)
        self.assertEqual(pixal3d_shape_patch.apply(patched), patched)
        with self.assertRaises(RuntimeError):
            pixal3d_shape_patch.apply("int main() {}")

    @unittest.skipIf(sys.platform.startswith("win"), "the stand-in engine is a script")
    def test_trellis_runs_the_engine_on_its_own_weights(self):
        engine = self.tmp / "engine"
        (engine / "build").mkdir(parents=True)
        (engine / "models" / "trellis2-q8").mkdir(parents=True)
        for name in setup.TRELLIS_FILES:
            (engine / "models" / "trellis2-q8" / name).write_bytes(b"w")
        cli = engine / "build" / "trellis-cli"
        out_glb = glb({"scenes": [{"nodes": []}]})
        cli.write_text(f"#!{sys.executable}\nimport sys\nprint('ARGS', *sys.argv[1:])\n"
                       f"open(sys.argv[2], 'wb').write({out_glb!r})\n")
        cli.chmod(0o755)
        image = self.tmp / "in.png"
        image.write_bytes(png(6))
        log = self.tmp / "log.txt"
        ctx = StageContext("source", "mesh.generate.from-image", self.tmp, {"image": image}, {"seed": 3},
                           log, lambda: False)
        with mock.patch.dict(os.environ, {"APOLLO_PIXAL3D_DIR": str(engine)}):
            out = Trellis().run(ctx)
        self.assertIn("trellis2-q8 --seed 3 --res 1024", log.read_text())
        self.assertNotIn("--bg-removal", log.read_text())      # already cut out
        self.assertEqual((out.model, out.licences), ("TRELLIS.2-4B-q8", []))
        self.assertEqual(out.artifacts["mesh"].read_bytes(), out_glb)      # not turned: it already faces front
        self.assertEqual(default_registry().get("trellis-cpp").name, "TRELLIS.2")

    def test_a_download_with_the_wrong_checksum_is_discarded(self):
        source = self.tmp / "remote.bin"
        source.write_bytes(b"tampered")
        target = self.tmp / "local.bin"
        with self.assertRaises(RuntimeError):
            setup.fetch(source.as_uri(), target, "0" * 64)
        self.assertEqual(sorted(p.name for p in self.tmp.iterdir()), ["remote.bin"])

    def test_old_saved_plans_still_find_the_provider(self):
        self.assertEqual(default_registry().get("assetfurnace-pixal3d").id, "pixal3d")

    @unittest.skipIf(sys.platform.startswith("win"), "the stand-in engine is a script")
    def test_run_passes_the_settings_to_the_engine(self):
        engine = self.tmp / "engine"
        (engine / "build").mkdir(parents=True)
        (engine / "src").mkdir()
        (engine / "src" / "flow_runner.cpp").write_text(setup.STEPS_MARKER)
        (engine / "models" / "pixal3d-sv").mkdir(parents=True)
        (engine / "models" / "pixal3d-sv" / setup.MANIFEST).write_text("{}")
        cli = engine / "build" / "trellis-cli"
        out_glb = glb({"scenes": [{"nodes": []}]})
        cli.write_text(f"#!{sys.executable}\nimport os, sys\n"
                       "print('ARGS', *sys.argv[1:])\nprint('STEPS', os.environ['PIXAL3D_STEPS'])\n"
                       f"open(sys.argv[-1], 'wb').write({out_glb!r})\n")
        cli.chmod(0o755)
        image = self.tmp / "in.png"
        image.write_bytes(png(2))
        log = self.tmp / "log.txt"
        ctx = StageContext("source", "mesh.generate.from-image", self.tmp, {"image": image}, {"seed": 0},
                           log, lambda: False)
        with mock.patch.dict(os.environ, {"APOLLO_PIXAL3D_DIR": str(engine)}):
            out = Pixal3D().run(ctx)
        text = log.read_text()
        self.assertIn("--bg-removal birefnet", text)
        self.assertIn("--seed 0 ", text)
        self.assertIn("STEPS 8", text)
        self.assertEqual((out.seed, out.metadata["steps"], out.metadata["engine_matting"]), (0, 8, True))
        self.assertEqual(len(out.licences), 1)



@unittest.skipUnless(BlenderLods().detect().installed, "needs Blender")
class TurnedModelTest(unittest.TestCase):
    def test_processing_keeps_a_parent_turn_and_centres_the_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            source = BlenderProcedural().run(StageContext(
                "source", "mesh.generate.procedural", work, {}, {"recipe": "crate", "seed": 1},
                work / "log.txt", lambda: False)).artifacts["mesh"]
            data = source.read_bytes()
            length = struct.unpack_from("<I", data, 12)[0]
            gltf = json.loads(data[20:20 + length])
            gltf["nodes"].append({"name": "away", "translation": [3, 0, -5],
                                  "children": gltf["scenes"][0]["nodes"]})
            gltf["scenes"][0]["nodes"] = [len(gltf["nodes"]) - 1]
            moved = work / "moved.glb"
            moved.write_bytes(glb(gltf, data[20 + length + 8:]))
            face_front(moved)
            out = BlenderProcessor().run(StageContext(
                "process", "mesh.process", work, {"mesh": moved}, {}, work / "log.txt", lambda: False))
            info = glb_reader.read(out.artifacts["mesh"])
            self.assertAlmostEqual(info.bounds_min[0] + info.bounds_max[0], 0, places=2)
            self.assertAlmostEqual(info.bounds_min[2] + info.bounds_max[2], 0, places=2)


@unittest.skipUnless(BlenderLods().detect().installed, "needs Blender")
class PropSheetTest(unittest.TestCase):
    def test_a_sheet_becomes_upright_props_in_reading_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            sheet = work / "sheet.glb"
            # Seen from the front (Blender looks along +Y): x is left to right, z is up.
            # Heights: top left 1.0, top right 0.8, bottom left 0.6, bottom right 0.4.
            script = work / "make.py"
            script.write_text(
                "import bpy\nbpy.ops.wm.read_factory_settings(use_empty=True)\n"
                "for x, z, h in ((-2, 3, 1.0), (2, 3, 0.8), (-2, 0, 0.6), (2, 0, 0.4)):\n"
                "    bpy.ops.mesh.primitive_cube_add(size=1, location=(x, 0, z))\n"
                "    bpy.context.object.scale = (0.5, 0.5, h)\n"
                f"bpy.ops.export_scene.gltf(filepath={str(sheet)!r}, export_format='GLB')\n")
            procs.run([BlenderLods().detect().location, "-b", "--factory-startup", "--python", script],
                      work / "log.txt")
            out = BlenderProps().run(StageContext(
                "props", "mesh.split-props", work, {"mesh": sheet},
                {"target_height_m": 2.0, "lods": 1, "max_triangles": 100}, work / "log.txt", lambda: False))
            self.assertEqual(out.metadata["props"], 4)
            heights = [glb_reader.read(out.artifacts[f"prop_{n:02d}"]).size[1] for n in range(1, 5)]
            for got, expected in zip(heights, (2.0, 1.6, 1.2, 0.8)):
                self.assertAlmostEqual(got, expected, places=2)
            self.assertIn("prop_04_lod1", out.artifacts)


class LevelsOfDetailTest(unittest.TestCase):
    def stages(self, **params):
        return {s.id: s for s in pipelines.get("prop-3d").build({"name": "x", "seed": 1, **params})}

    def test_levels_are_off_unless_asked_for(self):
        self.assertNotIn("lods", self.stages())
        self.assertEqual(self.stages(lods="2")["lods"].params["levels"], 2)
        with self.assertRaises(ValueError):
            self.stages(lods="4")

    def test_a_sheet_gets_two_levels_unless_told_otherwise(self):
        def levels(**params):
            stages = pipelines.get("prop-sheet-3d").build({"source": "import", "path": "a.glb", **params})
            return next(s for s in stages if s.id == "props").params["lods"]
        self.assertEqual((levels(), levels(lods="0")), (2, 0))

    def test_only_models_count_as_generative_ai(self):
        flagged = {p.id for p in default_registry().all() if p.generative_ai}
        self.assertLessEqual({"pixal3d", "mflux-flux2"}, flagged)
        self.assertNotIn("birefnet", flagged)

    @unittest.skipUnless(BlenderLods().detect().installed, "needs Blender")
    def test_each_level_has_fewer_triangles(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            source = BlenderProcedural().run(StageContext(
                "source", "mesh.generate.procedural", work, {}, {"recipe": "barrel", "seed": 1},
                work / "log.txt", lambda: False))
            out = BlenderLods().run(StageContext(
                "lods", "mesh.lod", work, {"mesh": source.artifacts["mesh"]}, {"levels": 2},
                work / "log.txt", lambda: False))
            first, second = out.metadata["levels"]
            self.assertLess(first["triangles"], first["from"])
            self.assertLess(second["triangles"], first["triangles"])
            self.assertTrue(out.artifacts["lod2"].exists())


if __name__ == "__main__":
    unittest.main()
