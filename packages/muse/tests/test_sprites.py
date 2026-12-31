"""2D sprites: the plan, what it refuses, and the processing on made-up pictures."""

from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from muse import pipelines
from muse.models.sprite.provider import SCRIPT, SpriteProcess
from muse.lib.ai_defaults import mlx_venv_python
from muse.models.sam.parts_provider import PLACE


def plan(**params):
    return {s.id: s for s in pipelines.get("sprite-2d").build(params)}


class SpritePlanTest(unittest.TestCase):
    def test_each_variation_is_drawn_and_cut_out_before_processing(self):
        stages = plan(prompt="a coin", variations=3, seed=10)
        self.assertEqual([stages[f"draw-{n}"].params["seed"] for n in (1, 2, 3)], [10, 11, 12])
        self.assertEqual(stages["sprites"].inputs, {f"image_{n}": f"cutout-{n}:image" for n in (1, 2, 3)})
        self.assertEqual(stages["validate"].approval, "after")

    def test_a_kept_background_skips_the_cutout(self):
        stages = plan(source="import", image="a.png", background="keep")
        self.assertNotIn("cutout-1", stages)
        self.assertEqual(stages["sprites"].inputs, {"image_1": "reference:source"})

    def test_a_pixel_redraw_sits_before_the_cutout_and_fixes_the_grid(self):
        stages = plan(prompt="a coin", style="pixel", redraw="yes", pixel_canvas="32")
        self.assertEqual(list(stages)[:3], ["draw-1", "pixelize-1", "cutout-1"])
        self.assertEqual(stages["pixelize-1"].params["canvas"], 32)
        self.assertEqual(stages["cutout-1"].inputs, {"image": "pixelize-1:image"})
        self.assertEqual(stages["sprites"].params["lattice"], 8)
        self.assertNotIn("pixelize-1", plan(prompt="a coin", redraw="yes"))          # smooth style: no redraw

    def test_what_it_refuses(self):
        box = [0.1, 0.1, 0.5, 0.5]
        for params, why in (({}, "what to draw"), ({"prompt": "x", "style": "pixel", "block": 500}, "between 2 and 128"),
                            ({"prompt": "x", "parts": "not json"}, "must be a list"),
                            ({"prompt": "x", "parts": [{"name": "a", "box": box}]}, "whole picture first"),
                            ({"parts_version": "v0001", "style": "pixel", "parts": [{"name": "a", "box": box}]}, "smooth art"),
                            ({"parts_version": "v0001", "parts": [{"name": "atlas", "box": box}]}, "its own name"),
                            ({"parts_version": "v0001", "parts": [{"name": "a", "box": [0.5, 0, 0.4, 1]}]}, "x0 < x1"),
                            ({"prompt": "x", "variations": 20}, "between 1 and 8"),
                            ({"prompt": "x", "split": "yes", "background": "keep"}, "transparent background"),
                            ({"source": "import"}, "a picture")):
            with self.subTest(params=params), self.assertRaisesRegex(ValueError, why):
                plan(**params)

    def test_each_part_is_drawn_whole_from_the_finished_picture_then_placed(self):
        parts = [{"name": "Left Arm", "box": [0.1, 0.2, 0.4, 0.6], "describe": "the left arm with its glove"},
                 {"name": "lid", "box": [0, 0, 1, 0.5], "from": "v0002", "pivot": [0.5, 0.5]}]
        stages = plan(parts=json.dumps(parts), parts_version="v0001", svg="yes")
        self.assertEqual(list(stages), ["base", "part-left-arm", "part-cut-left-arm", "part-cut-lid", "place",
                                        "sprites", "preview", "validate", "package"])
        self.assertEqual(stages["part-left-arm"].inputs, {"image": "base:picture"})
        self.assertEqual(stages["part-left-arm"].params["what"], "the left arm with its glove")
        self.assertEqual(stages["sprites"].inputs, {"placement": "place:placement"})
        kept = plan(parts=stages["place"].params["parts"], parts_version="v0001")      # as a saved version hands them on
        self.assertEqual(kept["place"].params["parts"], stages["place"].params["parts"])


@unittest.skipUnless(SpriteProcess().detect().installed, "needs numpy, Pillow and SciPy in the AI environment")
class SpriteProcessingTest(unittest.TestCase):
    """Run in the AI environment, on pictures drawn here: shapes of different sizes on clear paper."""

    def make(self, *flags, size=(300, 200)):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name)
        draw = ("from PIL import Image, ImageDraw; import sys\n"
                f"im = Image.new('RGBA', {size}, (0, 0, 0, 0)); d = ImageDraw.Draw(im)\n"
                "d.rectangle((200, 20, 279, 59), fill=(255, 0, 0, 255))\n"        # second in reading order
                "d.ellipse((20, 25, 59, 64), fill=(0, 255, 0, 255))\n"            # first
                "d.rectangle((60, 120, 79, 179), fill=(0, 0, 255, 255))\n"        # next row
                "d.point((150, 100), fill=(0, 0, 0, 255))\n"                      # a stray mark
                "im.save(sys.argv[1])")
        subprocess.run([mlx_venv_python(), "-c", draw, str(folder / "in.png")], check=True)
        self.folder = folder
        done = subprocess.run([mlx_venv_python(), str(SCRIPT), str(folder / "in.png"), "--out", str(folder / "out"),
                               *flags], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        out = folder / "out"
        return (json.loads((out / "report.json").read_text())["sprites"],
                json.loads((out / "atlas.json").read_text()))

    def test_a_sheet_splits_in_reading_order_without_its_stray_marks(self):
        sprites, sheet = self.make("--transparent", "--split")
        self.assertEqual([(s["width"], s["height"]) for s in sprites], [(40, 40), (80, 40), (20, 60)])
        self.assertEqual(sheet["size"], [160, 120])          # two columns of 80 x 60 cells

    def test_one_picture_is_trimmed_to_what_is_drawn(self):
        sprites, _ = self.make("--transparent", "--padding", "3")
        self.assertEqual((sprites[0]["width"], sprites[0]["height"]), (266, 166))

    def test_pixel_art_has_the_size_and_palette_asked_for(self):
        sprites, _ = self.make("--transparent", "--split", "--size", "16", "--pixel", "--colours", "2", "--square")
        for s in sprites:
            self.assertEqual((s["width"], s["height"]), (16, 16))
        self.assertLessEqual(max(s["colours"] for s in sprites), 2)

    def test_placed_parts_become_svg_groups_that_turn_about_their_joint(self):
        """A bar drawn upright goes back lying down; a disc goes where its box is."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name)
        draw = ("from PIL import Image, ImageDraw; import json, sys; d = sys.argv[1]\n"
                "def picture(name, size, shapes):\n"
                "    im = Image.new('RGBA', size, (0, 0, 0, 0)); g = ImageDraw.Draw(im)\n"
                "    for kind, box, colour in shapes: getattr(g, kind)(box, fill=colour)\n"
                "    im.save(f'{d}/{name}.png')\n"
                "red, blue, green = (220, 30, 30, 255), (30, 60, 220, 255), (30, 180, 60, 255)\n"
                "picture('whole', (400, 400), [('rectangle', (60, 280, 339, 319), red), ('rectangle', (60, 280, 119, 319), blue),\n"
                "                              ('ellipse', (150, 60, 249, 159), green)])\n"
                "picture('bar', (100, 320), [('rectangle', (30, 20, 69, 299), red), ('rectangle', (30, 20, 69, 79), blue)])\n"
                "picture('disc', (200, 200), [('ellipse', (20, 20, 179, 179), green)])\n"
                "json.dump([{'name': 'bar', 'image': f'{d}/bar.png', 'box': [0.15, 0.7, 0.85, 0.8], 'pivot': [0.2, 0.75]},\n"
                "           {'name': 'disc', 'image': f'{d}/disc.png', 'box': [0.375, 0.15, 0.625, 0.4]}], open(f'{d}/parts.json', 'w'))\n")
        subprocess.run([mlx_venv_python(), "-c", draw, str(folder)], check=True)
        for argv in ([PLACE, folder / "whole.png", "--parts", folder / "parts.json",
                      "--out", folder],
                     [SCRIPT, "--placement", folder / "placement.json", "--out", folder / "out", "--svg"]):
            done = subprocess.run([mlx_venv_python(), "-B", *map(str, argv)], capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        bar, disc = json.loads((folder / "placement.json").read_text())["parts"]
        self.assertAlmostEqual(abs(bar["angle"]), 90, delta=4)             # turned to lie down, blue end left
        self.assertAlmostEqual(bar["cx"], 0.5, delta=0.02)
        self.assertAlmostEqual(bar["size"], 0.7, delta=0.04)
        self.assertAlmostEqual(disc["cy"], 0.275, delta=0.02)
        frames = json.loads((folder / "out" / "atlas.json").read_text())["frames"]
        self.assertAlmostEqual(frames[0]["source_x"] + frames[0]["pivot_x"], 80, delta=1)
        drawn = (folder / "out" / "assembled.svg").read_text()
        self.assertIn('<g id="bar" data-pivot="80 300"', drawn)
        self.assertLess(drawn.index('id="bar"'), drawn.index('id="disc"'))      # later parts lie on top


class PixelGridTest(unittest.TestCase):
    """The grid detector, in the AI environment: faked pixel art with a known answer."""

    CHECK = """
import sys, numpy as np
from PIL import Image, ImageFilter
sys.path.insert(0, sys.argv[1]); import pixelgrid
rng = np.random.default_rng(1)
palette = rng.integers(0, 256, (8, 3))
truth = palette[rng.integers(0, 8, (32, 24))].repeat(2, 0).repeat(2, 1)      # shapes a few pixels wide
dots = rng.random((64, 48)) < 0.3                                             # and single pixels
truth[dots] = palette[rng.integers(0, 8, int(dots.sum()))]
for pitch, blur, noise in ((11.7, 0.8, 6), (8.35, 0.7, 8)):
    ys = np.minimum((np.arange(int(64 * pitch)) / pitch).astype(int), 63)
    xs = np.minimum((np.arange(int(48 * pitch)) / pitch).astype(int), 47)
    big = Image.fromarray(truth[ys][:, xs].astype(np.uint8)).filter(ImageFilter.GaussianBlur(blur))
    a = np.clip(np.asarray(big).astype(int) + rng.integers(-noise, noise + 1, (len(ys), len(xs), 3)), 0, 255)
    rgba = np.dstack([a, np.full(a.shape[:2], 255)]).astype(np.uint8)
    out = pixelgrid.snap(rgba, pixelgrid.find(rgba))[..., :3].astype(int)
    assert out.shape == truth.shape, (pitch, out.shape)
    assert (np.abs(out - truth).max(-1) < 30).mean() > 0.99, pitch
ramp = np.tile(np.linspace(0, 255, 600).astype(np.uint8)[None, :, None], (600, 1, 3))
assert pixelgrid.find(np.dstack([ramp, np.full((600, 600), 255, np.uint8)])) is None, "a gradient has no grid"
disc = np.zeros((2400, 2400, 4), np.uint8)
y, x = np.mgrid[:2400, :2400]
for r, c in ((1120, 40), (800, 220), (360, 120)):
    disc[(x - 1200) ** 2 + (y - 1200) ** 2 < r * r] = (c, 255 - c, 90, 255)
disc = np.asarray(Image.fromarray(disc).resize((600, 600), Image.BOX))          # smooth edges
assert pixelgrid.find(disc) is None, "smooth round art has no grid"
"""

    @unittest.skipUnless(SpriteProcess().detect().installed, "needs numpy, Pillow and SciPy in the AI environment")
    def test_blurred_noisy_blocks_come_back_exactly_and_smooth_art_is_left_alone(self):
        done = subprocess.run([mlx_venv_python(), "-B", "-c", self.CHECK, str(SCRIPT.parent)],
                              capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)


if __name__ == "__main__":
    unittest.main()
