"""Pictures go into a list, are joined and come out in order."""

import tempfile
import unittest
from pathlib import Path

from tools.core.imageops import OPERATIONS

try:
    from PIL import Image
except ImportError:
    Image = None


def run(name, folder, params=None, **inputs):
    return OPERATIONS[name].run(inputs, params or {}, folder)


@unittest.skipUnless(Image, "Pillow not installed")
class ListTest(unittest.TestCase):
    def test_pictures_keep_their_order(self):
        folder = Path(tempfile.mkdtemp())
        pictures = {}
        for n, colour in enumerate(("red", "lime", "blue"), 1):
            pictures[f"image_{n}"] = folder / f"{colour}.png"
            Image.new("RGB", (4, 4), colour).save(pictures[f"image_{n}"])
        made = run("list.make", folder / "a", **pictures)["list"]
        both = run("list.join", folder / "b", list_1=made, list_2=made)["list"]
        out = run("list.split", folder / "c", {"start": 3}, list=both)
        colours = [Image.open(out[k]).convert("RGB").getpixel((0, 0)) for k in sorted(out)]
        self.assertEqual(colours, [(0, 0, 255), (255, 0, 0), (0, 255, 0), (0, 0, 255)])
        with self.assertRaisesRegex(ValueError, "there is no picture 9"):
            run("list.split", folder / "d", {"start": 9}, list=made)
