"""KILN / PAGAN / SEGAN providers. The KILN build test is real and runs only where kiln-gen is installed."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.core import glb
from tools.core.licensing import combine
from tools.core.providers import KINDS, StageContext
from tools.core.providers.textart import Kiln3D, Pagan, Segan, parse_json_output

PROVIDERS = (Kiln3D, Pagan, Segan)


def _ctx(tmp: Path, **params) -> StageContext:
    work = tmp / "work"
    work.mkdir()
    return StageContext("s1", "mesh.compile.from-text", work, {}, params, tmp / "stage.log", lambda: False, timeout_s=300)


class ContractTest(unittest.TestCase):
    def test_declarations(self):
        ids = set()
        for cls in PROVIDERS:
            p = cls()
            self.assertIn(p.kind, KINDS)
            self.assertNotIn(p.id, ids)
            ids.add(p.id)
            self.assertFalse(p.remote)
            self.assertFalse(p.requirements.network)
            self.assertFalse(p.requirements.uploads_user_data)
            self.assertTrue(p.requirements.evidence)
            self.assertEqual(len(p.capabilities), 1)
            self.assertIn(p.output_name, p.capabilities[0].outputs)
            self.assertEqual(combine(p.licences)["classification"], "not-applicable")

    def test_missing_tool_is_reported_not_raised(self):
        with mock.patch("tools.core.locate.find", return_value=None):
            for cls in PROVIDERS:
                status = cls().detect()
                self.assertFalse(status.installed)
                self.assertIn(cls.env_var, status.missing[0])

    def test_kiln_never_takes_a_plain_kiln_command(self):
        # instruktlabs/kiln (Node) also installs `kiln`; only kiln-gen or the override is accepted.
        self.assertEqual(Kiln3D.program, "kiln-gen")
        self.assertEqual(Kiln3D.aliases, ())

    def test_bad_names_are_refused(self):
        with tempfile.TemporaryDirectory() as d:
            ctx = _ctx(Path(d), name="../evil")
            with self.assertRaises(ValueError):
                Kiln3D()._name(ctx)

    def test_parse_json_output_takes_the_last_object(self):
        text = '$ kiln-gen --json build\nwarming up\n{"ok":true,"written":["a.glb"]}\n'
        self.assertEqual(parse_json_output(text)["written"], ["a.glb"])
        with self.assertRaises(ValueError):
            parse_json_output("no json here")

    def test_segan_flags_samples_as_unknown(self):
        self.assertEqual(Segan().extra_licences("kit: chiptune\nnotes: c4"), [])
        recs = Segan().extra_licences("layer:\n  sound: freesound:12345\n")
        self.assertEqual(recs[0].classification, "unknown")
        self.assertIn("FREESOUND_API_KEY", Segan.scrub_env)


@unittest.skipUnless(Kiln3D().detect().installed, "kiln-gen not installed")
class KilnBuildTest(unittest.TestCase):
    def test_template_builds_a_readable_glb(self):
        with tempfile.TemporaryDirectory() as d:
            ctx = _ctx(Path(d), name="pilot", template="bean", style="soft_toy")
            out = Kiln3D().run(ctx)
            mesh = out.artifacts["mesh"]
            self.assertEqual(out.kinds["mesh"], "mesh.glb")
            self.assertTrue(mesh.is_relative_to(ctx.work_dir))
            self.assertIn("manifest", out.artifacts)
            report = glb.read(mesh)
            self.assertGreater(report.triangles, 0)
            self.assertEqual(report.errors, [])
            self.assertTrue(out.metadata["version"].startswith("kiln"))

    def test_source_text_is_compiled(self):
        with tempfile.TemporaryDirectory() as d:
            first = _ctx(Path(d), name="pilot", template="bean")
            source = (Kiln3D().run(first) and (first.work_dir / "project/models/pilot.kiln.yaml").read_text())
            second_dir = Path(d) / "again"
            second_dir.mkdir()
            out = Kiln3D().run(_ctx(second_dir, source=source))
            self.assertEqual(out.artifacts["mesh"].name, "pilot.glb")
            third_dir = Path(d) / "third"
            third_dir.mkdir()
            with self.assertRaisesRegex(ValueError, "must match"):
                Kiln3D().run(_ctx(third_dir, name="robot", source=source))

    def test_build_errors_are_readable(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(RuntimeError, r"build failed: E\d+"):
                Kiln3D().run(_ctx(Path(d), source="name: broken\nparts: 12\n"))


@unittest.skipUnless(Pagan().detect().installed, "pagan-gen not installed")
class PaganBuildTest(unittest.TestCase):
    def test_sprite_builds_a_readable_png(self):
        with tempfile.TemporaryDirectory() as d:
            ctx = _ctx(Path(d), name="hero", source="""name: hero
size: [16, 16]
pivot: [8, 16]
status: draft
style_version: 1
tags: []
frames:
  main: |
    ................
    ................
    ................
    ................
    ................
    ................
    ................
    ................
    ................
    ................
    ................
    ................
    ................
    ................
    ................
    ................
""")
            out = Pagan().run(ctx)
            image = out.artifacts["image"]
            self.assertEqual(out.kinds["image"], "image.png")
            self.assertTrue(image.is_relative_to(ctx.work_dir))
            self.assertIn("manifest", out.artifacts)
            self.assertTrue(image.exists())
            self.assertGreater(image.stat().st_size, 0)
            self.assertTrue(out.metadata["version"].startswith("pagan"))

    def test_scaffold_without_source_is_refused(self):
        # PAGAN needs an explicit source; it cannot scaffold from nothing here.
        with tempfile.TemporaryDirectory() as d:
            ctx = _ctx(Path(d), name="hero")
            with self.assertRaises(ValueError):
                Pagan().run(ctx)


@unittest.skipUnless(Segan().detect().installed, "segan-gen not installed")
class SeganBuildTest(unittest.TestCase):
    def test_sfx_builds_a_readable_wav(self):
        with tempfile.TemporaryDirectory() as d:
            ctx = _ctx(Path(d), name="hit", source="""name: hit
category: sfx
duration: 0.3
status: draft
style_version: 1
tags: []
layers:
  - id: tone
    osc: pulse
    duty: 0.5
    pitch: [[0, C5], [0.1, G5]]
    slide: true
    env: [0.002, 0.08, 0.5, 0.1]
    length: 0.15
    gain: -6
""")
            out = Segan().run(ctx)
            audio = out.artifacts["audio"]
            self.assertIn(out.kinds["audio"], ("audio.wav", "audio.ogg"))
            self.assertTrue(audio.is_relative_to(ctx.work_dir))
            self.assertIn("manifest", out.artifacts)
            self.assertTrue(audio.exists())
            self.assertGreater(audio.stat().st_size, 0)
            self.assertTrue(out.metadata["version"].startswith("segan"))

    def test_segan_scrubs_freesound_key(self):
        self.assertIn("FREESOUND_API_KEY", Segan.scrub_env)


if __name__ == "__main__":
    unittest.main()
