"""The list of Blender helpers, and that every vendored script's local imports are there."""

from __future__ import annotations

import ast
import unittest

from tools.core import blender_helpers


class Helpers(unittest.TestCase):
    def test_every_entry_says_how_to_run_it(self):
        found = blender_helpers.catalog()
        self.assertGreaterEqual(len(found["helpers"]), 35)
        for helper in found["helpers"]:
            with self.subTest(helper["script"]):
                self.assertTrue(helper["does"] and helper["run"])
                self.assertIn(helper["mode"], ("live", "headless", "internal"))

    def test_nothing_they_import_from_each_other_is_missing(self):
        root = blender_helpers.ROOT
        for path in root.rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if not isinstance(node, ast.ImportFrom) or node.level or not node.module:
                    continue
                parts = node.module.split(".")
                if parts[0] in ("scripts", "image_to_3dlab") and len(parts) > 1:
                    self.assertTrue((root / parts[0] / f"{parts[1]}.py").is_file(), f"{path.name}: {node.module}")
                elif parts[0].startswith("blender_") or parts[0].endswith(("_pose", "_gait")):
                    self.assertTrue((root / "scripts" / f"{parts[0]}.py").is_file(), f"{path.name}: {node.module}")


if __name__ == "__main__":
    unittest.main()
