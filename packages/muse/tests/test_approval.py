"""A licence that limits use is a warning the person approves, not a refusal."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from hephaestus import optin

from hephaestus.components import installer as components
from muse.models.sf3d import component as models_3d
from hephaestus.hardware import probe
from hephaestus.licensing import LicenceRecord
from hephaestus.providers import (
    UNSUPPORTED, Provider, ProviderStatus, Requirements, approval_needed, assess, default_registry)



class Limited(Provider):
    id = "limited"
    name = "Limited model"
    capabilities = ("image.generate",)
    requirements = Requirements()
    licences = (LicenceRecord("Some Research License", "non-commercial", source_url="https://example.invalid/l"),)

    def detect(self):
        return ProviderStatus(True)

    def run(self, ctx):
        raise NotImplementedError


class Approval(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        patcher = mock.patch.dict(os.environ, {"APOLLO_DATA_DIR": tmp.name})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_off_until_the_person_approves_then_judged_normally(self):
        needed = approval_needed(Limited())
        self.assertIn("WARNING", needed.terms)
        before = assess(Limited(), probe(), ProviderStatus(True))
        self.assertEqual(before.level, UNSUPPORTED)
        self.assertIn("approve", " ".join(before.reasons))
        optin.accept("limited", "PT", needed)
        self.assertNotEqual(assess(Limited(), probe(), ProviderStatus(True)).level, UNSUPPORTED)
        optin.revoke("limited")
        self.assertEqual(assess(Limited(), probe(), ProviderStatus(True)).level, UNSUPPORTED)

    def test_every_limited_provider_and_component_can_be_approved_in_the_app(self):
        warned = components.warnings()
        for provider in default_registry().all():
            needed = approval_needed(provider)
            if needed:
                with self.subTest(provider.id):
                    self.assertIn(needed.id, warned)
                    self.assertIsNotNone(components.get(needed.id))

    def test_the_warning_has_a_row_on_machines_that_cannot_install(self):
        with mock.patch("muse.models.sf3d.install.platform_name", return_value=None):
            component = models_3d.sf3d()
        self.assertTrue(component.terms)
        self.assertFalse(component.installable)
        self.assertIn("Apple Silicon", component.hint)


if __name__ == "__main__":
    unittest.main()
