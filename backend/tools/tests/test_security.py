"""Security contract tests (TESTING.md: security layer).

Plugin loading: nothing is discovered automatically; only `APOLLO_PLUGINS` entries
(`module:Class`) are imported, a broken plugin must not take the studio down, and an empty list
loads nothing.
"""

from __future__ import annotations

import os
import unittest
from unittest import mock

from tools.core.providers import Registry
from tools.core.plugins import load_plugins


class PluginSecurityTest(unittest.TestCase):
    def setUp(self):
        self._old = os.environ.get("APOLLO_PLUGINS")

    def tearDown(self):
        if self._old is None:
            os.environ.pop("APOLLO_PLUGINS", None)
        else:
            os.environ["APOLLO_PLUGINS"] = self._old

    def test_empty_apollo_plugins_loads_nothing(self):
        os.environ["APOLLO_PLUGINS"] = ""
        reg = Registry()
        loaded = load_plugins(reg)
        self.assertEqual(loaded, [])
        self.assertEqual(len(reg.all()), 0)

    def test_only_listed_plugins_are_loaded(self):
        os.environ["APOLLO_PLUGINS"] = "tools.tests.test_security:GoodPlugin"
        reg = Registry()
        loaded = load_plugins(reg)
        self.assertEqual(loaded, ["tools.tests.test_security:GoodPlugin"])
        self.assertEqual(len(reg.all()), 1)
        self.assertIsInstance(reg.all()[0], GoodPlugin)

    def test_broken_plugin_does_not_crash_studio(self):
        os.environ["APOLLO_PLUGINS"] = "no.such.module:DoesNotExist"
        reg = Registry()
        loaded = load_plugins(reg)
        self.assertEqual(loaded, [])
        self.assertEqual(len(reg.all()), 0)

    def test_malformed_entry_without_colon_is_skipped(self):
        os.environ["APOLLO_PLUGINS"] = "no-colon-entry"
        reg = Registry()
        loaded = load_plugins(reg)
        self.assertEqual(loaded, [])
        self.assertEqual(len(reg.all()), 0)

    def test_comma_separated_multiple_plugins(self):
        os.environ["APOLLO_PLUGINS"] = (
            "tools.tests.test_security:GoodPlugin, "
            "no.such.module:X, "
            "tools.tests.test_security:GoodPlugin")
        reg = Registry()
        loaded = load_plugins(reg)
        # GoodPlugin loaded once (first occurrence); the broken one skipped; duplicate skipped
        # (registry.register raises on duplicate id).
        self.assertEqual(len(reg.all()), 1)


class GoodPlugin:
    """A plugin provider shape: module:Class importable for the test above."""

    id = "good-plugin"
    name = "Good Plugin"
    homepage = "https://example.com"
    kind = "local-process"
    remote = False
    generative_ai = False
    install_hint = ""
    capabilities = []
    requirements = None  # type: ignore[assignment]
    licences = []

    def detect(self):
        from tools.core.providers import ProviderStatus
        return ProviderStatus(True, "1.0.0", None, message="ok")

    def run(self, ctx):
        raise NotImplementedError


if __name__ == "__main__":
    unittest.main()
