"""The studio core's commands: one module each, listed once."""

import contextlib
import io
import os
import pkgutil
import sys
import tempfile
import unittest
from importlib import import_module
from unittest import mock

from hephaestus import cli
from muse import outputs
from muse.cli import asset
from apollo_games.lib import cli as entry


class CommandModulesTest(unittest.TestCase):
    def test_every_command_module_is_found_once(self):
        packages = (cli.__name__, "muse.cli")
        modules = {f"{p}.{m.name}" for p in packages for m in pkgutil.iter_modules(import_module(p).__path__)}
        self.assertEqual(modules - {"hephaestus.cli.output"}, {command.__name__ for command in cli.commands()})
        orders = [command.ORDER for command in cli.commands()]
        self.assertEqual(sorted(set(orders)), orders)

    def test_every_asset_command_has_a_handler(self):
        parser = entry.build_parser()
        domains = next(a for a in parser._actions if a.dest == "domain").choices
        commands = next(a for a in domains["asset"]._actions if a.dest == "asset_cmd").choices
        self.assertEqual(set(commands), set(asset._HANDLERS))


class AssetInspectTest(unittest.TestCase):
    def test_a_file_is_inspected_without_entering_the_library(self):
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as library, \
                mock.patch.dict(os.environ, {"APOLLO_LIBRARY": library}), \
                mock.patch.object(outputs, "inspect_file", return_value={"triangles": 12}), \
                mock.patch.object(sys, "argv", ["apollo", "asset", "inspect", "model.glb", "--json"]), \
                contextlib.redirect_stdout(out):
            self.assertEqual(entry.main(), 0)
        self.assertIn('"triangles": 12', out.getvalue())


if __name__ == "__main__":
    unittest.main()
