"""The guided templates and joining texts made during a run."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from muse.workflow import versions
from hephaestus import workflow
from muse import workflow_library
from hephaestus.assets import Library
from hephaestus.pipeline import run
from hephaestus.providers import ProviderStatus, default_registry
from muse.models.birefnet.provider import BirefNet
from muse.models.pixel_match.provider import PixelMatch
from apollo_games.guided_templates import _HEIGHT, _TALL, GUIDED_TEMPLATES
from hephaestus.workflow.compiler import compile_workflow


def stages(name):
    data = workflow_library.build(name)
    asked = {key: "x" for key, spec in data["inputs"].items() if "default" not in spec}
    return data, {s.id: s for s in compile_workflow(data).build(asked)}


class GuidedTest(unittest.TestCase):
    def test_what_is_typed_reaches_the_picture_prompt_through_a_wire(self):
        _, found = stages("guided-game-asset")
        self.assertEqual(found["writer"].params["prompt"], "x")
        self.assertEqual(found["concept"].inputs, {"prompt": "writer:text"})
        self.assertIn("{}", found["concept"].wired["prompt"])

    def test_they_are_graphs_with_the_optional_tools_and_without(self):
        for installed in (True, False):
            status = lambda self: ProviderStatus(installed)
            with mock.patch.object(BirefNet, "detect", status), mock.patch.object(PixelMatch, "detect", status):
                for name in GUIDED_TEMPLATES:
                    with self.subTest(name, installed=installed):
                        stages(name)

    def test_a_character_is_made_from_four_sides_and_animated(self):
        _, found = stages("guided-animated-character")
        self.assertEqual(found["source"].inputs, {
            "image": "front-cutout:image", "back": "back-cutout:image", "right": "right-cutout:image"})
        self.assertNotIn("cutout", found)
        self.assertEqual(found["rig"].provider, "skintokens")
        self.assertEqual(found["animate"].params["motions"], "walk,idle")
        self.assertEqual(found["validate"].inputs["mesh"], "animate:mesh")
        self.assertIn(1.8, [s.params.get("target_height_m") for s in found.values()])

    def test_the_picture_is_drawn_from_the_guide_and_checked_against_it(self):
        _, found = stages("guided-art-guide")
        self.assertEqual(found["sheet"].inputs, {"context_1": "read:text", "context_2": "read:sheet"})
        self.assertEqual(found["writer"].inputs, {"context_1": "sheet:json"})
        self.assertEqual(found["check"].inputs, {"context_1": "sheet:json", "context_2": "concept:image"})

    def test_every_node_is_in_one_numbered_frame_and_none_overlap(self):
        for name in GUIDED_TEMPLATES:
            data = workflow_library.build(name)
            groups = data["groups"]
            self.assertEqual([g["title"].split(".")[0] for g in groups],
                             [str(n + 1) for n in range(len(groups))], name)
            cards = [(n["position"]["x"], n["position"]["y"], _TALL.get(n["type"], _HEIGHT), n["id"])
                     for n in data["nodes"]]
            for x, y, height, nid in cards:
                for other_x, other_y, _, other in cards:
                    if other != nid and x == other_x and other_y >= y:
                        self.assertGreaterEqual(other_y - y, height, f"{name} {nid} {other}")
            for node in data["nodes"]:
                x, y = node["position"]["x"], node["position"]["y"]
                inside = sum(g["x"] <= x < g["x"] + g["width"] and g["y"] <= y < g["y"] + g["height"]
                             for g in groups)
                self.assertEqual(inside, 0 if node["type"] == "utility.note" else 1, f"{name} {node['id']}")


class JoinTest(unittest.TestCase):
    def test_two_made_texts_become_one_in_the_order_of_their_ports(self):
        def said(nid, text):
            return {"id": nid, "type": "text.value", "params": {"text": text}}

        data = {"schema": workflow.SCHEMA, "id": "join", "nodes": [
                    said("second", "a red roof"), said("first", "a stone well"),
                    {"id": "both", "type": "text.join", "params": {"delimiter": ", "}}],
                "edges": [{"source": source, "sourcePort": "text", "target": "both", "targetPort": port}
                          for source, port in (("second", "text_10"), ("first", "text_2"))]}
        with tempfile.TemporaryDirectory() as tmp:
            lib = Library(Path(tmp) / "lib")
            asset = lib.create("Well")["id"]
            record = lib.new_version(asset, "workflow-join", {})
            record["workflow"] = data
            lib.save_version(record)
            done = run(lib, asset, record["version"], versions.pipeline_of(record), default_registry(),
                       log=lambda m: None)
            self.assertEqual(done["status"], "completed", done)
            found = list(Path(tmp).rglob("both/**/text.txt"))
            self.assertEqual([f.read_text(encoding="utf-8") for f in found][:1], ["a stone well, a red roof"])
