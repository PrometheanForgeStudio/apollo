"""Qwen-Image: off until approved, pinned downloads, and the arguments sd-cli is given."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from muse.models.flux import klein, install as sdcpp_setup
from muse import pipelines
from hephaestus import optin

from hephaestus.components import installer as components
from hephaestus.hardware import probe
from hephaestus.providers import UNSUPPORTED, ProviderStatus, assess, default_registry
from muse.pipelines.builtin.views import back_stages
from muse.pipelines.builtin.views import picture_provider


class Qwen(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        patcher = mock.patch.dict(os.environ, {"APOLLO_DATA_DIR": tmp.name, "APOLLO_SDCPP_DIR": tmp.name,
                                               "APOLLO_OPTINS": str(self.root / "opt-ins.json")})
        patcher.start()
        self.addCleanup(patcher.stop)

    def _install(self):
        (self.root / "models").mkdir(exist_ok=True)
        for f in (*sdcpp_setup.QWEN, *sdcpp_setup.FULL):
            sdcpp_setup.path_of(f[3]).write_bytes(b"x")
        (self.root / "sd-cli").write_bytes(b"x")
        (self.root / "sd-cli.exe").write_bytes(b"x")

    def test_off_until_approved(self):
        component = components.get("qwen-image")
        self.assertFalse(component.installable)
        self.assertIn("WARNING", component.terms)
        for pid in ("qwen-image", "qwen-views"):
            self.assertEqual(assess(default_registry().get(pid), probe(), ProviderStatus(True)).level, UNSUPPORTED)
        optin.accept("qwen-image", "PT")
        self.assertNotEqual(assess(default_registry().get("qwen-image"), probe(), ProviderStatus(True)).level,
                            UNSUPPORTED)

    def test_an_edit_reads_the_reference_through_the_vision_projector(self):
        self._install()
        reference = self.root / "front.png"
        reference.write_bytes(b"not a picture")
        argv, _ = klein.command("turn around", 3, 8, self.root / "out.png", reference=reference, model="qwen")
        words = [str(a) for a in argv]
        self.assertEqual(words[words.index("--llm_vision") + 1],
                         str(sdcpp_setup.path_of("mmproj-Qwen3VL-8B-Instruct-Q8_0.gguf")))
        self.assertIn("qwen_image_2.1-Q8_0.gguf", words[words.index("--diffusion-model") + 1])
        plain, _ = klein.command("a crate", 3, 8, self.root / "out.png", width=700, height=768, model="qwen")
        self.assertEqual(plain[plain.index("-W") + 1], "704")          # multiples of 32

    def test_removing_one_model_keeps_the_other(self):
        self._install()
        sdcpp_setup.remove_weights("qwen")
        self.assertIsNone(sdcpp_setup.weights("qwen"))
        self.assertIsNotNone(sdcpp_setup.weights("flux"))

    def test_the_choice_picks_the_provider_of_every_picture(self):
        self.assertEqual(picture_provider({}), "flux2-back-view")
        self.assertEqual(picture_provider({"picture_model": "qwen"}, False), "qwen-image")
        stages = back_stages({"picture_model": "qwen"}, 1, "cutout:image")
        self.assertEqual(stages[0].provider, "qwen-views")
        with self.assertRaises(ValueError):
            picture_provider({"picture_model": "other"})


if __name__ == "__main__":
    unittest.main()
