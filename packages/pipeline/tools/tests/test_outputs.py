"""What can be checked of outputs.py without Blender."""

import tempfile
import unittest
from pathlib import Path

from tools.core import outputs
from tools.core.assets import Library


class OutputsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.library = Library(self.root / "library")
        self.asset = self.library.create("Stool")["id"]

    def test_a_new_reference_replaces_the_old(self):
        for name in ("first.png", "second.jpg"):
            picture = self.root / name
            picture.write_bytes(name.encode())
            outputs.set_reference(self.library, self.asset, picture)
        kept = outputs.reference_of(self.library, self.asset)
        self.assertEqual(kept.name, "reference.jpg")
        self.assertEqual(len(list(kept.parent.glob("reference.*"))), 1)

    def test_only_pictures_are_references(self):
        other = self.root / "model.glb"
        other.write_bytes(b"glTF")
        with self.assertRaises(ValueError):
            outputs.set_reference(self.library, self.asset, other)

    def test_unknown_checks_and_formats_are_refused(self):
        with self.assertRaises(ValueError):
            outputs.check(self.library, self.asset, "v0001", "guess")
        with self.assertRaises(ValueError):
            outputs.convert(self.library, self.asset, "v0001", "exe")


if __name__ == "__main__":
    unittest.main()
