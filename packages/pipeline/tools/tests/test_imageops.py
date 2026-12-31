"""The model-free operations on game pictures, on real pixels. Skipped without Pillow."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from muse import imageops, workflow_library
from hephaestus import workflow
from hephaestus.assets import Library
from apollo_games.game_templates import GAME_TEMPLATES
from muse.imageops.base import Image
from hephaestus.pipeline import run
from hephaestus.providers import default_registry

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
        return {name: json.loads(p.read_text()) if p.suffix == ".json"
                else Image.open(p).convert("RGBA") if p.suffix == ".png" else p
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

    def test_pictures_are_placed_by_numbers(self):
        red, blue = self.picture((4, 4), RED), self.picture((2, 2), BLUE)
        joined, _ = self.run_op("image.concat", {"image_2": blue, "image_1": red}, gap=1)
        self.assertEqual((joined["image"].size, joined["image"].getpixel((5, 1))), ((7, 4), BLUE))
        cut, files = self.run_op("image.crop", {"image": red}, x=1, width=2)
        self.assertEqual((cut["image"].size, cut["region"]["of"]), ((2, 4), [4, 4]))
        back, _ = self.run_op("mask.stitch", {"image": red, "patch": blue, "region": files["region"]})
        self.assertEqual((back["image"].getpixel((0, 0)), back["image"].getpixel((1, 0))), (RED, BLUE))
        put, _ = self.run_op("image.paste", {"image": red, "patch": blue}, x=3, y=-1)
        self.assertEqual((put["image"].getpixel((3, 0)), put["image"].getpixel((3, 1))), (BLUE, RED))
        soft, _ = self.run_op("image.paste", {"image": self.picture((16, 16), RED),
                                              "patch": self.picture((16, 16), BLUE)}, feather=4)
        self.assertEqual(soft["image"].getpixel((0, 0)), RED)

    def test_channels_and_transparency(self):
        art = self.picture((4, 4), (10, 20, 30, 40))
        split, files = self.run_op("image.split-channels", {"image": art})
        self.assertEqual(split["blue"].getpixel((0, 0))[0], 30)
        packed, _ = self.run_op("image.combine-channels", {"red": files["blue"], "green": files["red"]})
        self.assertEqual(packed["image"].getpixel((0, 0)), (30, 10, 0, 255))
        apart, files = self.run_op("image.split-alpha", {"image": art})
        self.assertEqual(apart["image"].getpixel((0, 0)), (10, 20, 30, 255))
        together, _ = self.run_op("image.set-alpha", {"image": files["image"], "mask": files["mask"]})
        self.assertEqual(together["image"].getpixel((0, 0)), (10, 20, 30, 40))

    def test_masks_by_shape_and_brightness(self):
        art = self.picture((10, 10), RED, [((0, 0, 5, 10), WHITE)])
        square, _ = self.run_op("mask.rect", {"image": art}, left=0.5)
        self.assertEqual(square["mask"].getbbox(), (0, 0, 10, 10))  # the preview is opaque
        self.assertEqual((square["mask"].getpixel((4, 0)), square["mask"].getpixel((5, 0))), ((0, 0, 0, 255), WHITE))
        oval, _ = self.run_op("mask.ellipse", {"image": art})
        self.assertEqual((oval["mask"].getpixel((5, 5)), oval["mask"].getpixel((0, 0))), (WHITE, (0, 0, 0, 255)))
        bright, _ = self.run_op("mask.threshold", {"image": art})
        self.assertEqual((bright["mask"].getpixel((1, 1)), bright["mask"].getpixel((8, 8))), (WHITE, (0, 0, 0, 255)))

    def test_every_filter_runs_and_keeps_transparency(self):
        art = self.picture((24, 24), CLEAR, [((4, 4, 20, 20), RED)])
        for name in imageops.filters.FILTERS:
            with self.subTest(name):
                made, _ = self.run_op("image.filter", {"image": art}, filter=name)
                self.assertEqual((made["image"].size, made["image"].getpixel((0, 0))[3]), ((24, 24), 0))
        self.assertEqual(set(imageops.filters.FILTERS), set(workflow.NODE_TYPES["image.filter"].choices["filter"]))

    def test_words_normals_and_formats(self):
        written, _ = self.run_op("image.text", {}, text="one two three four", width=128, padding=8, size=16)
        self.assertEqual(written["image"].width, 128)
        self.assertGreater(written["image"].height, 35)
        flat = self.picture((8, 8), (128, 128, 128, 255))
        normal, files = self.run_op("image.normal-from-height", {"image": flat})
        self.assertEqual(normal["image"].getpixel((3, 3)), (128, 128, 255, 255))
        turned, _ = self.run_op("image.normal-convert", {"image": files["image"]})
        self.assertEqual(turned["image"].getpixel((3, 3)), (128, 127, 255, 255))
        for kind, suffix in imageops.files.FORMATS.items():
            with self.subTest(kind):
                _, made = self.run_op("image.convert", {"image": self.picture((8, 8), RED)}, format=kind)
                self.assertEqual(made["image"].suffix, f".{suffix}")
                with Image.open(made["image"]) as im:
                    self.assertEqual(im.size, (8, 8))

    def test_a_gif_is_made_and_taken_apart(self):
        frames = {"image_1": self.picture((4, 4), RED), "image_2": self.picture((4, 4), BLUE)}
        _, made = self.run_op("image.gif", frames, fps=5)
        apart, _ = self.run_op("image.gif-frames", {"image": made["image"]})
        self.assertEqual((apart["layout"]["fps"], len(apart["layout"]["frames"])), (5.0, 2))
        self.assertEqual(apart["sheet"].size, (8, 4))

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
        # test_drawing runs the SVG one; one with a model is compiled in test_diffusion.
        needs_a_model = {name for name, (*_, graph) in GAME_TEMPLATES.items()
                         if any(n["type"].startswith("diffusion.") or n["type"] in ("image.camera-views", "mesh.refine") for n in graph["nodes"])}
        for name in set(GAME_TEMPLATES) - {"sprite-svg"} - needs_a_model:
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

    def test_a_tiling_check_and_a_packed_map_run(self):
        rough = self.picture((16, 16), (200, 200, 200, 255), [((0, 0, 8, 16), (90, 90, 90, 255))])
        metal = self.picture((16, 16), (0, 0, 0, 255))
        nodes = [("rough", "file.picture", {"path": str(rough)}), ("metal", "file.picture", {"path": str(metal)}),
                 ("seamless", "tile.seamless", {}), ("seen", "tile.preview", {}),
                 ("orm", "image.combine-channels", {}), ("normal", "image.normal-from-height", {}),
                 ("gif", "image.gif", {}), ("apart", "image.gif-frames", {}),
                 ("webp", "image.convert", {"format": "webp"}), ("label", "image.text", {"text": "ORM"}),
                 ("row", "image.concat", {})]
        wires = [("rough:image", "seamless:image"), ("seamless:image", "seen:image"),
                 ("rough:image", "orm:green"), ("metal:image", "orm:blue"), ("rough:image", "normal:image"),
                 ("rough:image", "gif:image_1"), ("metal:image", "gif:image_2"), ("gif:image", "apart:image"),
                 ("orm:image", "webp:image"), ("webp:image", "row:image_1"), ("label:image", "row:image_2")]
        data = {"schema": workflow.SCHEMA, "id": "maps",
                "nodes": [{"id": n, "type": k, "params": p} for n, k, p in nodes],
                "edges": [{"source": a.split(":")[0], "sourcePort": a.split(":")[1], "target": b.split(":")[0],
                           "targetPort": b.split(":")[1]} for a, b in wires]}
        library = Library(self.dir / "library")
        asset = library.create("Stone")["id"]
        pipe = workflow.compile_workflow(data)
        record = library.new_version(asset, pipe.id, {})
        record["workflow"] = data
        library.save_version(record)
        done = run(library, asset, record["version"], pipe, default_registry(), log=lambda m: None)
        self.assertEqual(done["status"], "completed", done["stages"])
        kinds = {name: a["kind"] for name, a in done["artifacts"].items()}
        self.assertEqual((kinds["orm:image"], kinds["webp:image"], kinds["gif:image"]),
                         ("image.png", "image.webp", "image.gif"))
        self.assertTrue(done["artifacts"]["webp:image"]["path"].endswith(".webp"), done["artifacts"]["webp:image"])


if __name__ == "__main__":
    unittest.main()
