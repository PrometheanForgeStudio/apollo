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
            pictures[f"item_{n}"] = folder / f"{colour}.png"
            Image.new("RGB", (4, 4), colour).save(pictures[f"item_{n}"])
        made = run("list.make", folder / "a", **pictures)["list"]
        both = run("list.join", folder / "b", list_1=made, list_2=made)["list"]
        out = run("list.split", folder / "c", {"start": 3}, list=both)
        colours = [Image.open(out[k]).convert("RGB").getpixel((0, 0)) for k in sorted(out)]
        self.assertEqual(colours, [(0, 0, 255), (255, 0, 0), (0, 255, 0), (0, 0, 255)])
        with self.assertRaisesRegex(ValueError, "there is no number 9"):
            run("list.split", folder / "d", {"start": 9}, list=made)

    def test_a_list_holds_other_files_as_they_are(self):
        folder = Path(tempfile.mkdtemp())
        (folder / "words.txt").write_text("hello")
        (folder / "model.glb").write_bytes(b"glTF-bytes")
        made = run("list.make", folder / "a", item_1=folder / "words.txt", item_2=folder / "model.glb")["list"]
        out = run("list.split", folder / "b", {"start": 1}, list=made)
        self.assertEqual([out["item_1"].suffix, out["item_2"].read_bytes()], [".txt", b"glTF-bytes"])
        with self.assertRaisesRegex(ValueError, "list of pictures"):
            run("image.page", folder / "c", {"columns": 1, "width": 200, "height": 200, "gutter": 4,
                                             "order": "left-to-right", "captions": "", "speed_lines": ""}, list=made)

    def test_a_page_keeps_its_art_and_lettering_apart(self):
        folder = Path(tempfile.mkdtemp())
        Image.new("RGB", (64, 64), "red").save(folder / "red.png")
        made = run("list.make", folder / "a", item_1=folder / "red.png")["list"]
        out = run("image.page", folder / "b", {"columns": 1, "width": 400, "height": 400, "gutter": 8,
                                               "order": "left-to-right", "captions": '"Run!"', "speed_lines": "1"},
                  list=made)
        self.assertEqual(sorted(out), ["art", "image", "lettering", "pdf"])
        self.assertTrue(out["pdf"].read_bytes().startswith(b"%PDF"))
        self.assertEqual(Image.open(out["lettering"]).getpixel((4, 4))[3], 0)
