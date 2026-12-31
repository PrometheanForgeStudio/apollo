"""FLUX.2 Klein through stable-diffusion.cpp, checked with stand-in files (no engine is run)."""

from __future__ import annotations

import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from muse.models.flux import klein, install as sdcpp_setup


class SdcppTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        env = mock.patch.dict(os.environ, {"APOLLO_SDCPP_DIR": str(self.root), "APOLLO_PICTURE_ENGINE": "sdcpp"})
        env.start()
        self.addCleanup(env.stop)

    def _install(self, files=sdcpp_setup.LIGHT):
        (self.root / "bin").mkdir()
        (self.root / "bin" / ("sd-cli.exe" if sys.platform == "win32" else "sd-cli")).touch()
        (self.root / "models").mkdir()
        for file in files:
            (self.root / "models" / Path(file[3]).name).touch()

    def test_nothing_installed_means_no_engine(self):
        self.assertIsNone(klein.engine())
        with self.assertRaisesRegex(RuntimeError, "no picture engine"):
            klein.command("a crate", 1, 4, self.root / "out.png")

    def test_words_and_a_reference_become_sd_cli_arguments(self):
        self._install()
        argv, _ = klein.command("a crate", 7, 4, self.root / "out.png", width=512, height=512)
        self.assertEqual(argv[argv.index("-p") + 1], "a crate")
        self.assertIn("flux-2-klein-4b-Q4_0.gguf", str(argv[argv.index("--diffusion-model") + 1]))
        self.assertNotIn("-r", argv)
        reference = self.root / "reference.png"
        reference.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\0\0\0\rIHDR" + struct.pack(">II", 2000, 1000))
        argv, _ = klein.command("seen from behind", 7, 4, self.root / "out.png", reference=reference)
        self.assertEqual(argv[argv.index("-r") + 1], reference)
        self.assertEqual((argv[argv.index("-W") + 1], argv[argv.index("-H") + 1]), ("1024", "512"))

    def test_the_full_weights_win_over_the_light_ones(self):
        self._install(sdcpp_setup.LIGHT + sdcpp_setup.FULL[:2])
        self.assertIn("Q8_0", sdcpp_setup.weights()["diffusion_model"].name)

    def test_setup_downloads_nothing_without_consent(self):
        with mock.patch.object(sys, "argv", ["sdcpp_setup"]), \
                mock.patch.object(sdcpp_setup.pixal3d_setup, "fetch") as fetch:
            self.assertEqual(sdcpp_setup.main(), 1)
        fetch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
