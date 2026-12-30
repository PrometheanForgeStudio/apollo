"""The basic nodes: values worked out into settings, and pictures edited without a model."""

import tempfile
import unittest
from pathlib import Path

from tools.core import pipeline, workflow
from tools.core.assets import Library
from tools.core.imageops.base import Image
from tools.core.pipeline import PlanError
from tools.core.providers import default_registry
from tools.core.values import calculate


def node(nid, kind, **params):
    return {"id": nid, "type": kind if "." in kind else f"basic.{kind}", "params": params}


def graph(nodes, *edges, **more):
    """An edge is written "source:port>target:port"."""
    made = []
    for edge in edges:
        source, target = edge.split(">")
        a, b = source.split(":")
        c, d = target.split(":")
        made.append({"source": a, "sourcePort": b, "target": c, "targetPort": d})
    return {"schema": "apollo.workflow/1", "id": "t", "nodes": nodes, "edges": made, **more}


def opened(path: Path):
    with Image.open(path) as im:
        im.load()
        return im


class CalculateTest(unittest.TestCase):
    def test_arithmetic(self):
        self.assertEqual(calculate("max(a, b) * 2 if a > 1 else 0", {"a": 3, "b": 4}), 8)

    def test_nothing_is_executed_and_nothing_huge_made(self):
        for text in ("__import__('os')", "a.real", "(1).__class__", "open('x')", "10 ** 10 ** 10", "1/0", "x + 1"):
            with self.assertRaises(ValueError, msg=text):
                calculate(text, {"a": 1})


class ValueTest(unittest.TestCase):
    def test_values_fill_settings_of_other_nodes(self):
        data = graph(
            [node("size", "primitive-int", value={"input": "size"}),
             node("twice", "comfy-math-expression", expression="a * 2"),
             node("join", "string-concatenate", string_a="red", string_b="castle", delimiter=" "),
             node("load", "load-image", path="in.png"),
             node("scale", "image-scale"),
             node("save", "save-image")],
            "size:int>twice:a", "twice:int>scale:width", "size:int>scale:height",
            "join:string>save:filename_prefix", "load:image>scale:image", "scale:image>save:images",
            inputs={"size": {"default": 8}})
        stages = {s.id: s for s in workflow.compile_workflow(data).build({})}
        self.assertEqual(sorted(stages), ["load", "save", "scale"])     # a value is no stage
        self.assertEqual((stages["scale"].params["width"], stages["scale"].params["height"]), (16, 8))
        self.assertEqual(stages["save"].params["filename_prefix"], "red castle")
        self.assertEqual(sorted(stages["scale"].inputs), ["image"])
        again = {s.id: s for s in workflow.compile_workflow(data).build({"size": 20})}
        self.assertEqual(again["scale"].params["width"], 40)
        self.assertEqual(workflow.node_stages(data, "twice"), [])

    def test_a_required_setting_may_be_connected_but_not_left_to_a_muted_node(self):
        data = graph([node("where", "primitive-string", value="in.png"), node("load", "load-image")],
                     "where:string>load:path")
        [stage] = workflow.compile_workflow(data).build({})
        self.assertEqual(stage.params["path"], "in.png")
        data["nodes"][0]["mode"] = "mute"
        with self.assertRaisesRegex(PlanError, "path is required"):
            workflow.compile_workflow(data)

    def test_a_value_goes_into_a_prompt_around_the_written_text_and_into_no_script(self):
        words = node("words", "primitive-string", value="a fox")
        data = graph([words, node("agent", "agent.run", prompt="Draw {} at night")], "words:string>agent:prompt")
        [stage] = workflow.compile_workflow(data).build({})
        self.assertEqual(stage.params["prompt"], "Draw a fox at night")
        with self.assertRaisesRegex(PlanError, "a value cannot go into it"):
            workflow.compile_workflow(graph([words, data["nodes"][1]], "words:string>agent:context_1"))
        script = graph([words, node("script", "text.script")], "words:string>script:script")
        with self.assertRaisesRegex(PlanError, "no such port|does not fit"):
            workflow.compile_workflow(script)

    def test_the_wrong_type_does_not_connect(self):
        data = graph([node("text", "primitive-string"), node("load", "load-image", path="a"),
                      node("scale", "image-scale")], "text:string>scale:width", "load:image>scale:image")
        with self.assertRaisesRegex(PlanError, "does not fit"):
            workflow.compile_workflow(data)


@unittest.skipIf(Image is None, "Pillow is not installed")
class PictureTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.picture = self.root / "in.png"
        im = Image.new("RGBA", (8, 4), (200, 100, 0, 255))
        im.putpixel((0, 0), (200, 100, 0, 0))
        im.save(self.picture)

    def run_graph(self, data):
        library = Library(self.root / "library")
        asset = library.create("Picture", category="other")["id"]
        version = library.new_version(asset, "workflow-t", {})["version"]
        record = pipeline.run(library, asset, version, workflow.compile_workflow(data), default_registry(),
                              log=lambda line: None)
        self.assertEqual(record["status"], "completed", record.get("error"))
        folder = library.version_dir(asset, version)
        return {name: opened(folder / art["path"]) for name, art in record["artifacts"].items()}

    def test_a_graph_edits_a_picture_without_a_model(self):
        made = self.run_graph(graph(
            [node("load", "load-image", path=str(self.picture)),
             node("grow", "image-scale-by", scale_by=2.0),
             node("pad", "image-pad-for-outpaint", left=4, feathering=0),
             node("back", "mask-to-image"), node("mask", "image-to-mask"), node("flip", "invert-mask"),
             node("cut", "image-crop", width=8, height=8, x=4, y=0),
             node("over", "image-composite-masked"), node("inv", "image-invert"),
             node("save", "save-image", filename_prefix="my picture")],
            "load:image>grow:image", "grow:image>pad:image", "pad:mask>back:mask", "back:image>mask:image",
            "mask:mask>flip:mask", "pad:image>cut:image", "cut:image>inv:image", "pad:image>over:destination",
            "inv:image>over:source", "flip:mask>over:mask", "over:image>save:images"))
        self.assertEqual(made["load:mask"].getpixel((0, 0)), 255)    # white where transparent
        self.assertEqual(made["load:mask"].getpixel((1, 1)), 0)
        self.assertEqual(made["pad:image"].size, (20, 8))
        self.assertEqual([made["pad:mask"].getpixel((x, 4)) for x in (0, 4)], [255, 0])
        self.assertEqual(made["cut:image"].size, (8, 8))
        self.assertEqual(made["over:image"].getpixel((4, 4)), (55, 155, 255, 255))    # inverted where kept
        self.assertEqual(made["over:image"].getpixel((0, 4)), (127, 127, 127, 255))   # the padding, untouched
        self.assertTrue(made["save:image"].filename.endswith("my-picture.png"))


if __name__ == "__main__":
    unittest.main()
