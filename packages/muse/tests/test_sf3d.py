"""Stable Fast 3D stays off until agreed to; checked with stand-ins (the model is never run)."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from hephaestus import optin
from muse.models.sf3d import install as sf3d_setup
from muse.models.sf3d import component as models_3d
from muse.models.sf3d.provider import StableFast3D


class Sf3dTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        env = mock.patch.dict(os.environ, {"APOLLO_OPTINS": str(root / "opt-ins.json"),
                                           "APOLLO_SF3D_DIR": str(root / "sf3d")})
        env.start()
        self.addCleanup(env.stop)

    def test_off_until_the_terms_are_agreed_to(self):
        self.assertIn("off until you agree", StableFast3D().detect().missing[0])
        with self.assertRaisesRegex(RuntimeError, "agree to its licence"):
            sf3d_setup.setup()
        optin.accept("sf3d", "PT")          # its limit is revenue, not territory
        self.assertNotIn("off until you agree to its licence", StableFast3D().detect().missing)

    def test_the_metal_fix_is_applied_once_to_both_kernels(self):
        source = "a\n" + sf3d_setup._OLD + "b\n" + sf3d_setup._OLD
        patched = sf3d_setup.patch_baker(source)
        self.assertEqual(patched.count(sf3d_setup.PATCHED), 2)
        self.assertEqual(sf3d_setup.patch_baker(patched), patched)
        with self.assertRaisesRegex(RuntimeError, "no longer matches"):
            sf3d_setup.patch_baker("something else")

    def test_it_is_listed_with_its_terms_on_a_mac(self):
        with mock.patch.object(models_3d.sf3d_setup.sys, "platform", "darwin"):
            found = models_3d.sf3d()
        self.assertTrue(found.terms)
        self.assertFalse(found.installable)


if __name__ == "__main__":
    unittest.main()
