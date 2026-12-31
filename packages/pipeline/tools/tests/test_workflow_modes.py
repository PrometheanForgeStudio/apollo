"""Muted and bypassed nodes, reroutes, notes and groups."""

from __future__ import annotations

import unittest

from hephaestus import workflow
from hephaestus.pipeline import PlanError


def graph(*nodes, edges=(), **more):
    return {
        "schema": workflow.SCHEMA,
        "id": "modes",
        "nodes": [{"id": n, "type": t, **extra} for n, t, extra in nodes],
        "edges": [
            dict(zip(("source", "sourcePort", "target", "targetPort"), (*a.split(":"), *b.split(":"))))
            for a, b in edges
        ],
        **more,
    }


DRAW = ("draw", "image.generate", {"params": {"prompt": "a crate"}})
CUT = ("cut", "image.remove-background", {})
PIXELS = ("pixels", "image.pixelize", {})
CHAIN = [("draw:image", "cut:image"), ("cut:image", "pixels:image")]


def stages(data) -> dict:
    return {s.id: s for s in workflow.compile_workflow(data).build({})}


class ModesTest(unittest.TestCase):
    def test_a_muted_node_and_what_needs_it_do_not_run(self):
        made = stages(graph(DRAW, ("cut", CUT[1], {"mode": "mute"}), PIXELS, edges=CHAIN))
        self.assertEqual(list(made), ["draw"])

    def test_a_bypassed_node_hands_on_its_input(self):
        made = stages(graph(DRAW, ("cut", CUT[1], {"mode": "bypass"}), PIXELS, edges=CHAIN))
        self.assertEqual(list(made), ["draw", "pixels"])
        self.assertEqual(made["pixels"].inputs, {"image": "draw:image"})

    def test_bypassing_the_first_node_leaves_nothing_to_hand_on(self):
        made = stages(
            graph(("draw", DRAW[1], {**DRAW[2], "mode": "bypass"}), CUT, ("note", "utility.note", {}),
                  ("other", "image.generate", {"params": {"prompt": "a barrel"}}), edges=CHAIN[:1])
        )  # fmt: skip
        self.assertEqual(list(made), ["other"])

    def test_nothing_left_to_run_is_a_problem(self):
        with self.assertRaisesRegex(PlanError, "nothing would run"):
            workflow.compile_workflow(graph(("draw", DRAW[1], {**DRAW[2], "mode": "mute"})))

    def test_reroutes_are_followed(self):
        data = graph(
            DRAW,
            ("a", "utility.reroute", {}),
            ("b", "utility.reroute", {}),
            CUT,
            edges=[("draw:image", "a:in"), ("a:out", "b:in"), ("b:out", "cut:image")],
        )
        self.assertEqual(stages(data)["cut"].inputs, {"image": "draw:image"})

    def test_what_comes_through_a_reroute_has_to_fit(self):
        data = graph(
            DRAW,
            ("a", "utility.reroute", {}),
            ("look", "mesh.inspect", {}),
            edges=[("draw:image", "a:in"), ("a:out", "look:mesh")],
        )
        with self.assertRaisesRegex(PlanError, "image does not fit a mesh port"):
            workflow.compile_workflow(data)

    def test_a_reroute_with_nothing_into_it_connects_nothing(self):
        with self.assertRaisesRegex(PlanError, "nothing is connected to image"):
            workflow.compile_workflow(
                graph(DRAW, ("a", "utility.reroute", {}), CUT, edges=[("a:out", "cut:image")])
            )

    def test_a_muted_node_needs_no_settings(self):
        made = stages(graph(DRAW, ("empty", "image.generate", {"mode": "mute"})))
        self.assertEqual(list(made), ["draw"])

    def test_the_main_file_is_not_a_muted_one(self):
        data = graph(DRAW, ("cut", CUT[1], {"mode": "mute"}), edges=CHAIN[:1], main="cut:image")
        self.assertEqual(workflow.compile_workflow(data).main_artifact, "draw:image")

    def test_modes_and_groups_are_checked(self):
        with self.assertRaisesRegex(PlanError, "mode is one of"):
            workflow.compile_workflow(graph(("draw", DRAW[1], {**DRAW[2], "mode": "off"})))
        with self.assertRaisesRegex(PlanError, "a group needs"):
            workflow.compile_workflow(graph(DRAW, groups=[{"title": "no size"}]))
        box = {"id": "g", "title": "Art", "x": 0, "y": 0, "width": 300, "height": 200}
        self.assertEqual(list(stages(graph(DRAW, groups=[box]))), ["draw"])


class NewModelNodesTest(unittest.TestCase):
    def test_they_compile_to_their_providers(self):
        data = graph(
            ("art", "image.pagan", {"params": {"source": "name: hero"}}),
            ("tune", "audio.segan", {"params": {"source": "name: jump"}}),
            ("atlas", "image.pad-atlas", {}),
            ("look", "image.report", {}),
            edges=[("art:image", "atlas:frames"), ("art:image", "look:image")],
        )
        made = stages(data)
        self.assertEqual(
            {nid: (s.capability, s.provider) for nid, s in made.items()},
            {
                "art": ("image.compile.from-text", "pagan"),
                "tune": ("audio.compile.from-text", "segan"),
                "atlas": ("image.pack.atlas", "2d"),
                "look": ("image.check.2d", "2d"),
            },
        )
        self.assertEqual(made["art"].params["name"], "sprite")


if __name__ == "__main__":
    unittest.main()
