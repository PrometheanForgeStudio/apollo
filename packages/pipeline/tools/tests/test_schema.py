"""The command tree the Studio web app draws its forms from."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

from hephaestus.lib.paths import REPO_ROOT
from apollo_games.lib.schema import schema


def _find(node, *path):
    for name in path:
        node = next(c for c in node["commands"] if c["name"] == name)
    return node


class SchemaTest(unittest.TestCase):
    def test_every_domain_is_listed(self):
        names = {c["name"] for c in schema()["commands"]}
        for domain in ("validate", "test", "manifest", "asset"):
            self.assertIn(domain, names)

    def test_command_line_prints_json(self):
        out = subprocess.run([sys.executable, "-m", "tools.lib.schema"], cwd=Path(__file__).resolve().parents[2],
                             capture_output=True, text=True, check=True).stdout
        self.assertEqual(json.loads(out)["commands"][0]["path"], [json.loads(out)["commands"][0]["name"]])


if __name__ == "__main__":
    unittest.main()