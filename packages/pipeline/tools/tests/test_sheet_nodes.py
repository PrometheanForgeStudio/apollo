"""Sheets, masks, sizes and file names, and that the new mesh and sound nodes make stages."""

import tempfile
import unittest
from pathlib import Path

from tools.core.imageops import OPERATIONS
from tools.core.pipeline import RunState
from tools.core.providers.contract import StageContext
from tools.core.workflow.catalog.export import file as export_file
from tools.core.workflow.compiler import compile_workflow
from tools.tests.test_basic_nodes import graph, node

try:
    from PIL import Image
except ImportError:
    Image = None


def run(name, folder, params=None, **inputs):
    return OPERATIONS[name].run(inputs, params or {}, folder / "out")


@unittest.skipUnless(Image, "Pillow not installed")
class PictureTest(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        sheet = Image.new("RGB", (400, 300), "white")
        for box, colour in (((250, 20, 350, 100), "blue"), ((20, 30, 120, 130), "red"), ((40, 200, 300, 280), "black")):
            sheet.paste(colour, box)
        self.sheet = self.folder / "sheet.png"
        sheet.save(self.sheet)

    def test_a_sheet_is_split_in_reading_order(self):
        made = run("image.split-sheet", self.folder, {"tolerance": 24, "join": 0, "smallest": 0.005},
                   image=self.sheet)
        colours = [Image.open(made[f"part_{n}"]).convert("RGB").getpixel((20, 20)) for n in (1, 2, 3)]
        self.assertEqual((len(made), colours), (3, [(255, 0, 0), (0, 0, 255), (0, 0, 0)]))

    def test_a_picture_is_traced_into_one_path_for_each_colour(self):
        made = run("image.to-svg", self.folder, {"colours": 8, "tolerance": 1.0, "smallest_px": 4}, image=self.sheet)
        svg = made["svg"].read_text()
        self.assertEqual(svg.count("<path"), 4)  # the white ground and the three boxes
        self.assertIn('viewBox="0 0 400 300"', svg)

    def test_boxes_and_points_make_a_mask(self):
        made = run("mask.draw", self.folder, {"boxes": "0 0 0.5 0.5", "points": "0.75, 0.75", "radius": 0.05},
                   image=self.sheet)
        mask = Image.open(made["mask"])
        self.assertEqual([mask.getpixel(at) for at in ((10, 10), (300, 225), (390, 10))], [255, 255, 0])
        with self.assertRaisesRegex(ValueError, "4 numbers"):
            run("mask.draw", self.folder, {"boxes": "1 2", "points": "", "radius": 0.05}, image=self.sheet)

    def test_a_new_shape_keeps_the_subject_whole(self):
        made = run("image.keep-subject", self.folder, {"width": 100, "height": 200, "margin": 0.0},
                   image=self.sheet)
        out = Image.open(made["image"]).convert("RGB")
        self.assertEqual((out.size, out.getpixel((0, 0))), ((100, 200), (255, 255, 255)))

    def test_a_file_is_written_under_its_name(self):
        ctx = StageContext("save", "", self.folder, {"file": self.sheet}, {"name": "my sheet", "format": "webp"},
                           self.folder / "log.txt", lambda: False, 30)
        self.assertEqual(export_file.write(None, ctx).artifacts["file"].name, "my sheet.webp")
        ctx.params["name"] = "../out"
        with self.assertRaisesRegex(ValueError, "file name"):
            export_file.write(None, ctx)


class GraphTest(unittest.TestCase):
    def test_mesh_and_sound_nodes_make_stages(self):
        nodes = [node("pic", "file.picture", path="a.png"), node("relief", "mesh.relief"),
                 node("low", "mesh.relief", detail=16), node("bake", "mesh.bake"), node("on", "mesh.attach"),
                 node("sides", "mesh.render"), node("a", "file.audio", path="a.wav"), node("edit", "audio.edit")]
        data = graph(nodes, "pic:image>relief:image", "pic:image>low:image", "relief:mesh>bake:mesh",
                     "low:mesh>bake:low", "relief:mesh>on:mesh", "low:mesh>on:part", "relief:mesh>sides:mesh",
                     "a:audio>edit:audio", "a:audio>edit:audio_2")
        found = {s.id: s for s in compile_workflow(data).build({})}
        self.assertEqual(found["bake"].inputs, {"mesh": "relief:mesh", "low": "low:mesh"})
        self.assertEqual(found["edit"].inputs["audio_2"], "a:source")


if __name__ == "__main__":
    unittest.main()
