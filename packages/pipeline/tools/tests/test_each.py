"""A node runs once for each item of a list."""

import tempfile
import unittest
from pathlib import Path

from tools.core.workflow import versions
from tools.core import workflow
from tools.core.assets import Library
from tools.core.imageops import lists
from tools.core.pipeline import PlanError, run
from tools.core.providers import default_registry

try:
    from PIL import Image
except ImportError:
    Image = None


def graph(extra=None):
    nodes = [{"id": "a", "type": "file.picture", "params": {"path": "{a}"}},
             {"id": "b", "type": "file.picture", "params": {"path": "{b}"}},
             {"id": "all", "type": "list.make"},
             {"id": "flip", "type": "image.flip", "each": "image"},
             {"id": "again", "type": "image.flip", "each": "image"},
             {"id": "out", "type": "list.split"}]
    edges = [("a", "image", "all", "item_1"), ("b", "image", "all", "item_2"), ("all", "list", "flip", "image"),
             ("flip", "image", "again", "image"), ("again", "image", "out", "list")]
    return {"schema": workflow.SCHEMA, "id": "each", "nodes": [*nodes, *(extra or [])],
            "edges": [{"source": s, "sourcePort": p, "target": t, "targetPort": q} for s, p, t, q in edges]}


@unittest.skipUnless(Image, "Pillow not installed")
class EachTest(unittest.TestCase):
    def test_every_item_goes_through_and_comes_out_in_order(self):
        folder = Path(tempfile.mkdtemp())
        data = graph()
        for name, colour in (("a", "red"), ("b", "blue")):
            Image.new("RGB", (8, 8), colour).save(folder / f"{name}.png")
            next(n for n in data["nodes"] if n["id"] == name)["params"]["path"] = str(folder / f"{name}.png")
        library = Library(folder / "lib")
        asset = library.create("each")["id"]
        record = library.new_version(asset, "workflow-each", {})
        record["workflow"] = data
        library.save_version(record)
        done = run(library, asset, record["version"], versions.pipeline_of(record), default_registry(),
                   log=lambda m: None)
        self.assertEqual(done["status"], "completed", done["stages"])
        made = library.version_dir(asset, record["version"]) / done["artifacts"]["again:image"]["path"]
        self.assertEqual(len(lists._items(made)), 2)
        self.assertEqual(done["stages"]["again"]["metadata"]["items"], 2)

    def test_one_item_of_a_list_can_be_used(self):
        folder = Path(tempfile.mkdtemp())
        data = graph()
        flip = next(n for n in data["nodes"] if n["id"] == "flip")
        del flip["each"]
        flip["take"] = {"image": 2}
        data["nodes"] = [n for n in data["nodes"] if n["id"] not in ("again", "out")]
        data["edges"] = [e for e in data["edges"] if e["target"] not in ("again", "out")]
        for name, colour in (("a", "red"), ("b", "blue")):
            Image.new("RGB", (8, 8), colour).save(folder / f"{name}.png")
            next(n for n in data["nodes"] if n["id"] == name)["params"]["path"] = str(folder / f"{name}.png")
        library = Library(folder / "lib")
        asset = library.create("take")["id"]
        record = library.new_version(asset, "workflow-each", {})
        record["workflow"] = data
        library.save_version(record)
        done = run(library, asset, record["version"], versions.pipeline_of(record), default_registry(),
                   log=lambda m: None)
        self.assertEqual(done["status"], "completed", done["stages"])
        made = library.version_dir(asset, record["version"]) / done["artifacts"]["flip:image"]["path"]
        self.assertEqual(Image.open(made).convert("RGB").getpixel((0, 0)), (0, 0, 255))

    def test_a_list_is_needed_on_the_port_it_runs_over(self):
        data = graph()
        data["edges"] = [e for e in data["edges"] if e["target"] != "flip"]
        with self.assertRaisesRegex(PlanError, "connect a list to image"):
            workflow.compile_workflow(data)
