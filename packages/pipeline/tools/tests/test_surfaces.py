"""Tiles and materials: the plan everywhere, the pixels where Pillow is."""

import importlib.util
import random
import tempfile
import unittest
from pathlib import Path

from tools.core import pipelines

PIL = importlib.util.find_spec("PIL") is not None


def plan(pipeline, **params):
    return {s.id: s for s in pipelines.get(pipeline).build(params)}


class PlanTest(unittest.TestCase):
    def test_drawn_tiles_are_made_to_repeat_and_a_sheet_is_left_alone(self):
        drawn = plan("tileset-2d", prompt="grass\nstone")
        self.assertEqual(drawn["tiles"].inputs, {"image_1": "draw-1:image", "image_2": "draw-2:image"})
        self.assertTrue(drawn["tiles"].params["seamless"])
        sheet = plan("tileset-2d", source="import", image="a.png", tile_size=32)
        self.assertEqual((sheet["tiles"].params["seamless"], sheet["tiles"].params["cell_size"]), (False, 32))
        self.assertFalse(plan("tileset-2d", prompt="grass", style="pixel")["tiles"].params["seamless"])

    def test_godot_checks_the_resource_and_generic_has_none(self):
        self.assertIn("engine-import", plan("texture-pbr", prompt="oak planks"))
        self.assertNotIn("engine-import", plan("texture-pbr", prompt="oak planks", engine="generic"))

    def test_bad_values_are_named(self):
        for pipeline, params, what in (
            ("texture-pbr", {}, "what to draw"),
            ("texture-pbr", {"prompt": "oak", "size": 8}, "size"),
            ("texture-pbr", {"prompt": "oak", "roughness": 2}, "roughness"),
            ("tileset-2d", {"prompt": "\n".join("t" * 17)}, "at most 16"),
            ("tileset-2d", {"source": "import"}, "picture"),
        ):
            with self.subTest(params), self.assertRaisesRegex(ValueError, what):
                pipelines.get(pipeline).build(dict(params))


@unittest.skipUnless(PIL, "needs Pillow")
class PixelTest(unittest.TestCase):
    def setUp(self):
        from PIL import Image

        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.dir = Path(self.folder.name)
        rng = random.Random(1)
        # Noise on a slope from left to right: repeated as it is, it shows a line.
        self.slope = Image.new("RGB", (64, 64))
        self.slope.putdata([(x * 3 + rng.randint(0, 6),) * 3 for y in range(64) for x in range(64)])

    def test_a_seam_is_found_and_closed(self):
        from tools.core import surfaces

        self.assertFalse(surfaces.seam(self.slope)["left-right"]["clean"])
        joined = surfaces.seamless(self.slope)
        self.assertTrue(all(s["clean"] for s in surfaces.seam(joined).values()))
        self.assertEqual(joined.getpixel((32, 32)), self.slope.getpixel((32, 32)))

    def test_a_sheet_becomes_an_atlas_without_its_empty_cells(self):
        from PIL import Image

        from tools.core import surfaces

        sheet = Image.new("RGBA", (96, 32), (0, 0, 0, 0))
        sheet.paste((255, 0, 0, 255), (0, 0, 32, 32))
        sheet.paste((0, 255, 0, 255), (64, 0, 96, 32))
        sheet.save(self.dir / "sheet.png")
        layout = surfaces.tileset([self.dir / "sheet.png"], 16, 32, True, False, self.dir / "out")
        self.assertEqual([t["at"] for t in layout["tiles"]], [[0, 0], [1, 0]])
        resource = (self.dir / "out" / "tileset.tres").read_text()
        self.assertIn('path="atlas.png"', resource)
        self.assertIn("1:0/0 = 0", resource)
        with self.assertRaisesRegex(ValueError, "does not divide"):
            surfaces.tileset([self.dir / "sheet.png"], 16, 40, True, False, self.dir / "out")

    def test_a_flat_surface_has_a_flat_normal(self):
        from PIL import Image

        from tools.core import surfaces

        Image.new("RGB", (64, 64), (128, 90, 40)).save(self.dir / "flat.png")
        layout = surfaces.material(self.dir / "flat.png", 64, True, 1.0, 0.5, 0.0, self.dir / "out")
        self.assertEqual(Image.open(self.dir / "out" / "normal.png").getpixel((10, 10)), (128, 128, 255))
        self.assertEqual(Image.open(self.dir / "out" / "roughness.png").getpixel((10, 10)), 128)
        self.assertTrue(all(s["clean"] for m in layout["maps"].values() for s in m["seam"].values()))


if __name__ == "__main__":
    unittest.main()
