import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.core import optin, pipelines

from tools.core.components import installer as components
from tools.core.hardware import probe
from tools.core.providers import (SUITABLE, REDUCED, UNSUPPORTED, OTHER_MACHINE, ProviderStatus, assess,
                                  default_registry)
from tools.core.providers.hunyuan import Hunyuan3D


class HunyuanTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        env = mock.patch.dict(os.environ, {"APOLLO_OPTINS": str(self.root / "opt-ins.json"),
                                           "APOLLO_HUNYUAN_DIR": str(self.root / "engine")})
        env.start()
        self.addCleanup(env.stop)

    def test_it_is_off_until_agreed_to(self):
        self.assertIsNone(optin.accepted("hunyuan3d"))
        a = assess(Hunyuan3D(), probe(), ProviderStatus(True))
        self.assertEqual(a.level, UNSUPPORTED)
        with self.assertRaisesRegex(RuntimeError, "off"):
            Hunyuan3D().run(mock.Mock())
        component = components.get("hunyuan3d")
        self.assertFalse(component.installable)
        self.assertIn("South Korea", component.terms)
        with self.assertRaisesRegex(RuntimeError, "does not install"):
            components.install("hunyuan3d")

    def test_an_excluded_country_is_warned_recorded_and_still_needs_approval(self):
        self.assertIsNone(optin.accepted("hunyuan3d"))
        self.assertIn("WARNING", optin.HUNYUAN3D.terms)
        record = optin.accept("hunyuan3d", "pt")
        self.assertEqual((record["country"], record["outside_licence"]), ("PT", True))
        self.assertFalse(optin.accept("hunyuan3d", "BR")["outside_licence"])

    def test_a_country_must_be_a_country_code(self):
        for code in ("Portugal", "P", "12", ""):
            with self.subTest(code), self.assertRaises(ValueError):
                optin.accept("hunyuan3d", code)
        self.assertFalse((self.root / "opt-ins.json").exists())

    def test_agreeing_turns_it_on_and_revoking_off(self):
        self.assertEqual(optin.accept("hunyuan3d", "br")["country"], "BR")
        self.assertIn(assess(Hunyuan3D(), probe(), ProviderStatus(True)).level, (SUITABLE, REDUCED, OTHER_MACHINE))
        self.assertTrue(components.get("hunyuan3d").installable)
        optin.revoke("hunyuan3d")
        self.assertEqual(assess(Hunyuan3D(), probe(), ProviderStatus(True)).level, UNSUPPORTED)

    def test_a_record_without_a_country_does_not_count(self):
        (self.root / "opt-ins.json").write_text('{"hunyuan3d": {"country": ""}}')
        self.assertIsNone(optin.accepted("hunyuan3d"))

    def test_its_output_stays_marked_and_nothing_else_is_unblocked(self):
        classes = [lic.classification for lic in Hunyuan3D.licences]
        self.assertIn("territory-restricted", classes)
        optin.accept("hunyuan3d", "US")
        others = [p for p in default_registry().all() if getattr(p, "opt_in", None)]
        self.assertEqual([p.id for p in others], ["vecshape", "direct3d-normals", "hunyuan3d", "sf3d", "qwen-image", "qwen-views", "unimate"])
        self.assertIsNone(optin.accepted("sf3d"))          # agreeing to one model turns on no other

    def test_it_runs_the_shape_then_the_paint(self):
        """No model here: the two processes are stood in for, to check what they are given."""
        optin.accept("hunyuan3d", "US")
        picture = self.root / "cut.png"
        # A 1x1 RGBA PNG header is all has_alpha reads.
        picture.write_bytes(b"\x89PNG\r\n\x1a\n" + bytes(4) + b"IHDR" + bytes(9) + b"\x06" + bytes(8))
        calls = []

        def fake(argv, log, **kw):
            calls.append((argv, kw["env"].copy()))
            if "PAINT_OUT" in kw["env"]:
                out = Path(kw["env"]["PAINT_OUT"])
                out.mkdir()
                (out / "textured_mesh_pbr.glb").write_bytes(b"glb")

        ctx = mock.Mock(inputs={"image": str(picture)}, work_dir=self.root, params={"seed": 7}, log=self.root / "log",
                        timeout_s=60, cancelled=lambda: False)
        with mock.patch("tools.core.hunyuan_setup.missing", return_value=[]), \
                mock.patch("tools.core.hunyuan_setup.linux", return_value=False), \
                mock.patch("tools.core.procs.run", side_effect=fake):
            out = Hunyuan3D().run(ctx)
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0][0][-2:], ["--seed", "7"])
        self.assertEqual(calls[1][1]["PAINT_MESH"], str(self.root.resolve() / "shape.obj"))
        self.assertEqual(calls[1][1]["HF_HUB_OFFLINE"], "1")
        self.assertEqual(out.metadata["opted_in"]["country"], "US")

    def test_on_linux_it_runs_tencents_own_code_offline(self):
        optin.accept("hunyuan3d", "US")
        picture = self.root / "cut.png"
        picture.write_bytes(b"\x89PNG\r\n\x1a\n" + bytes(4) + b"IHDR" + bytes(9) + b"\x06" + bytes(8))
        calls = []

        def fake(argv, log, **kw):
            calls.append((argv, kw["env"]))
            Path(argv[3]).write_bytes(b"glb")

        ctx = mock.Mock(inputs={"image": str(picture)}, work_dir=self.root, params={"seed": 7}, log=self.root / "log",
                        timeout_s=60, cancelled=lambda: False)
        with mock.patch("tools.core.hunyuan_setup.missing", return_value=[]), \
                mock.patch("tools.core.hunyuan_setup.linux", return_value=True), \
                mock.patch("tools.core.procs.run", side_effect=fake):
            out = Hunyuan3D().run(ctx)
        self.assertEqual(calls[0][0][1].name, "generate_official.py")
        self.assertEqual(calls[0][1]["HF_HUB_OFFLINE"], "1")
        self.assertEqual(out.model, "Hunyuan3D-2.1")

    def test_a_picture_without_a_cutout_is_refused(self):
        optin.accept("hunyuan3d", "US")
        picture = self.root / "photo.jpg"
        picture.write_bytes(b"\xff\xd8\xff" + bytes(40))
        with mock.patch("tools.core.hunyuan_setup.missing", return_value=[]), \
                self.assertRaisesRegex(RuntimeError, "cut-out"):
            Hunyuan3D().run(mock.Mock(inputs={"image": str(picture)}))

    def test_the_prop_pipeline_cuts_the_subject_out_for_it(self):
        params = {"source": "image", "image": "a.png", "provider.source": "hunyuan3d"}
        with mock.patch("tools.core.providers.birefnet.BirefNet.detect", return_value=ProviderStatus(False)):
            stages = {s.id: s for s in pipelines.get("prop-3d").build(params)}
        self.assertEqual(stages["source"].provider, "hunyuan3d")
        self.assertEqual(stages["source"].inputs["image"], "cutout:image")
        self.assertNotIn("pixel-match", stages)


if __name__ == "__main__":
    unittest.main()
