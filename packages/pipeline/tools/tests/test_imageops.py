"""The model-free operations on game pictures, on real pixels. Skipped without Pillow."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.core import imageops, workflow, workflow_library
from tools.core.assets import Library
from tools.core.game_templates import GAME_TEMPLATES
from tools.core.imageops.base import Image
from tools.core.pipeline import run
from tools.core.providers import default_registry

RED, GREEN, BLUE, WHITE, CLEAR = (255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 255), (255, 255, 255, 255), (0, 0, 0, 0)


@unittest.skipIf(Image is None, "Pillow is not installed")
class OperationTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.made = 0

    def picture(self, size, colour=CLEAR, boxes=()) -> Path:
        im = Image.new("RGBA", size, colour)
        for box, fill in boxes:
            im.paste(fill, box)
        self.made += 1
        path = self.dir / f"in{self.made}.png"
        im.save(path)
        return path

    def run_op(self, capability, inputs, **params):
        kind = next(k for k in workflow.NODE_TYPES.values() if k.capability == capability)
        self.made += 1
        files = imageops.OPERATIONS[capability].run(inputs, {**kind.defaults, **params}, self.dir / f"out{self.made}")
        return {name: Image.open(p).convert("RGBA") if p.suffix == ".png" else json.loads(p.read_text())
                for name, p in files.items()}, files

    def test_every_operation_has_one_node(self):
        used = [k.capability for k in workflow.NODE_TYPES.values() if k.capability in imageops.OPERATIONS]
        self.assertEqual(sorted(used), sorted(imageops.OPERATIONS))
        for name, kind in workflow.NODE_TYPES.items():
            if kind.capability in imageops.OPERATIONS:
                operation = imageops.OPERATIONS[kind.capability]
                self.assertEqual(set(kind.outputs), set(operation.outputs), name)

    def test_a_palette_is_taken_drawn_with_and_swapped(self):
        art = self.picture((8, 8), RED, [((0, 0, 4, 8), BLUE), ((0, 0, 1, 1), CLEAR)])
        taken, files = self.run_op("image.palette.extract", {"image": art}, colours=4)
        self.assertEqual({c[:3] for _, c in taken["palette"].getcolors()}, {RED[:3], BLUE[:3]})
        other = self.picture((8, 8), (250, 10, 10, 255), [((0, 0, 4, 8), (10, 10, 240, 255))])
        drawn, _ = self.run_op("image.palette.apply", {"image": other, "palette": files["palette"]})
        self.assertEqual((drawn["image"].getpixel((6, 0)), drawn["image"].getpixel((1, 0))), (RED, BLUE))
        # Both ways at once: one swap does not feed the next.
        swapped, _ = self.run_op("image.palette.swap", {"image": art}, swaps="#ff0000 > #0000ff\n#0000ff>#ff0000")
        out = swapped["image"]
        self.assertEqual((out.getpixel((6, 0)), out.getpixel((1, 0)), out.getpixel((0, 0))[3]), (BLUE, RED, 0))

    def test_a_background_is_keyed_from_the_edge_only(self):
        art = self.picture((9, 9), WHITE, [((2, 2, 7, 7), RED), ((4, 4, 5, 5), WHITE)])
        made, _ = self.run_op("image.key", {"image": art})
        self.assertEqual((made["image"].getpixel((0, 0))[3], made["image"].getpixel((4, 4))), (0, WHITE))
        everywhere, _ = self.run_op("image.key", {"image": art}, edges_only=False)
        self.assertEqual(everywhere["image"].getpixel((4, 4))[3], 0)

    def test_enlarged_pixel_art_is_read_back(self):
        art = self.picture((4, 4), RED, [((1, 1, 2, 2), GREEN)])
        big, files = self.run_op("image.resize", {"image": art}, scale=6.0)
        self.assertEqual(big["image"].size, (24, 24))
        small, _ = self.run_op("image.snap-pixels", {"image": files["image"]})
        self.assertEqual((small["image"].size, small["image"].getpixel((1, 1))), ((4, 4), GREEN))

    def test_outline_trim_and_flip(self):
        art = self.picture((7, 7), CLEAR, [((2, 3, 3, 4), RED)])
        trimmed, files = self.run_op("image.trim", {"image": art}, padding=1)
        self.assertEqual(trimmed["image"].size, (3, 3))
        lined, _ = self.run_op("image.outline", {"image": files["image"]}, colour="#00ff00")
        self.assertEqual((lined["image"].size, lined["image"].getpixel((1, 2)), lined["image"].getpixel((2, 2))),
                         ((5, 5), GREEN, RED))
        wide = self.picture((3, 1), RED, [((2, 0, 3, 1), BLUE)])
        turned, _ = self.run_op("image.flip", {"image": wide}, quarter_turns=1)
        self.assertEqual((turned["image"].size, turned["image"].getpixel((0, 2))), ((1, 3), BLUE))

    def test_sheets_and_turns(self):
        frames = {f"image_{i}": self.picture((4, 4), c) for i, c in enumerate((RED, GREEN, BLUE), 1)}
        made, _ = self.run_op("sprite.sheet", frames, columns=2, padding=1)
        self.assertEqual(made["sheet"].size, (9, 9))
        self.assertEqual(made["layout"]["frames"][2], {"name": "image_3", "x": 0, "y": 5, "w": 4, "h": 4})
        arrow = self.picture((8, 8), CLEAR, [((3, 0, 5, 3), RED)])  # points up
        turned, _ = self.run_op("sprite.rotations", {"image": arrow}, directions=4)
        side = turned["layout"]["cell"][0]
        right = turned["sheet"].crop((side, 0, 2 * side, side)).getbbox()
        self.assertGreater(right[0], side // 2)

    def test_tiles(self):
        grass, water = self.picture((16, 16), GREEN), self.picture((16, 16), BLUE)
        made, _ = self.run_op("tile.edges", {"image": grass, "outer": water}, tile_size=16, border=2, pixel=True)
        sheet = made["sheet"]
        self.assertEqual(sheet.size, (64, 64))
        self.assertEqual(sheet.getpixel((8, 0)), BLUE)                  # tile 0: water all round
        self.assertEqual(sheet.getpixel((48 + 0, 48 + 0)), GREEN)       # tile 15: none
        self.assertEqual((sheet.getpixel((16 + 8, 0)), sheet.getpixel((16 + 8, 15))), (GREEN, BLUE))  # 1: north
        seen, _ = self.run_op("tile.preview", {"image": grass}, times=3)
        self.assertEqual(seen["image"].size, (48, 48))
        joined, _ = self.run_op("tile.seamless", {"image": self.picture((32, 32), RED, [((0, 0, 4, 32), BLUE)])})
        self.assertIn("after", joined["report"])

    def test_a_part_is_cropped_changed_and_put_back(self):
        art = self.picture((10, 10), RED)
        mask = self.picture((10, 10), (0, 0, 0, 255), [((4, 4, 6, 6), WHITE)])
        cut, files = self.run_op("mask.crop", {"image": art, "mask": mask}, padding=1)
        self.assertEqual(cut["image"].size, (4, 4))
        patch = self.picture((4, 4), BLUE)
        back, _ = self.run_op("mask.stitch",
                              {"image": art, "patch": patch, "region": files["region"], "mask": files["mask"]})
        self.assertEqual((back["image"].getpixel((5, 5)), back["image"].getpixel((3, 3))), (BLUE, RED))
        holes, _ = self.run_op("mask.apply", {"image": art, "mask": mask})
        self.assertEqual((holes["image"].getpixel((0, 0))[3], holes["image"].getpixel((5, 5))), (0, RED))
        grown, _ = self.run_op("mask.adjust", {"mask": mask}, grow=1)
        self.assertEqual(grown["mask"].getpixel((3, 3)), WHITE)

    def test_what_cannot_be_done_is_said(self):
        art = self.picture((4, 4), RED)
        for capability, params, problem in (
            ("image.palette.swap", {"swaps": "red"}, "#from > #to"),
            ("image.outline", {"colour": "nope"}, "not a colour"),
            ("image.resize", {"scale": 0.0}, "scale"),
        ):
            with self.subTest(capability), self.assertRaisesRegex(ValueError, problem):
                self.run_op(capability, {"image": art}, **params)

    def test_every_game_template_runs_on_pictures(self):
        picture = self.picture((32, 32), WHITE, [((8, 4, 24, 28), RED)])
        for name in set(GAME_TEMPLATES) - {"sprite-svg"}:  # test_drawing runs that one
            with self.subTest(name):
                data = workflow_library.build(name)
                library = Library(self.dir / f"library-{name}")
                asset = library.create("Hero")["id"]
                pipe = workflow.compile_workflow(data)
                params = workflow.run_params(data, {}, {k: str(picture) for k in data["inputs"]}, {"name": "hero"})
                record = library.new_version(asset, pipe.id, params)
                record["workflow"] = data
                library.save_version(record)
                done = run(library, asset, record["version"], pipe, default_registry(), log=lambda m: None)
                self.assertEqual(done["status"], "completed", done["stages"])

    def test_a_graph_of_them_runs(self):
        source = self.picture((8, 8), WHITE, [((2, 2, 6, 6), RED)])
        data = {
            "schema": workflow.SCHEMA,
            "id": "sprite",
            "nodes": [
                {"id": "file", "type": "file.picture", "params": {"path": str(source)}},
                {"id": "key", "type": "image.key"},
                {"id": "outline", "type": "image.outline"},
                {"id": "turns", "type": "sprite.rotations", "params": {"directions": 4}},
            ],
            "edges": [
                {"source": a, "sourcePort": "image", "target": b, "targetPort": "image"}
                for a, b in (("file", "key"), ("key", "outline"), ("outline", "turns"))
            ],
        }
        library = Library(self.dir / "library")
        asset = library.create("Hero")["id"]
        pipe = workflow.compile_workflow(data)
        record = library.new_version(asset, pipe.id, {})
        record["workflow"] = data
        library.save_version(record)
        done = run(library, asset, record["version"], pipe, default_registry(), log=lambda m: None)
        self.assertEqual(done["status"], "completed", done["stages"])
        self.assertEqual(done["artifacts"]["turns:sheet"]["kind"], "image.png")
        self.assertIn("turns:layout", done["artifacts"])


if __name__ == "__main__":
    unittest.main()
