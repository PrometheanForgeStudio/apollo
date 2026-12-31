"""Subgraphs: nodes used as one node."""

from __future__ import annotations

import copy
import unittest

from hephaestus import workflow
from hephaestus.pipeline import PlanError


def edge(a: str, b: str) -> dict:
    return dict(zip(("source", "sourcePort", "target", "targetPort"), (*a.split(":"), *b.split(":"))))


# Cut the background off a picture and make it pixel art.
CLEAN = {
    "title": "Clean up",
    "nodes": [{"id": "cut", "type": "image.remove-background"}, {"id": "pixels", "type": "image.pixelize"}],
    "edges": [edge("cut:image", "pixels:image")],
    "inputs": [{"name": "image", "to": [{"node": "cut", "port": "image"}]}],
    "outputs": [{"name": "image", "node": "pixels", "port": "image"}],
    "settings": [{"name": "canvas", "node": "pixels", "param": "canvas"}],
}
DRAW = {"id": "draw", "type": "image.generate", "params": {"prompt": "a crate"}}


def graph(*nodes, edges=(), subgraphs=None, **more):
    return {
        "schema": workflow.SCHEMA,
        "id": "parts",
        "nodes": list(nodes),
        "edges": [edge(*e) for e in edges],
        "subgraphs": subgraphs or {"clean": CLEAN},
        **more,
    }


def use(nid="clean", **more):
    return {"id": nid, "type": "subgraph.clean", **more}


def stages(data, until=None) -> dict:
    return {s.id: s for s in workflow.compile_workflow(data, until).build({})}


class SubgraphTest(unittest.TestCase):
    def test_its_nodes_run_under_their_own_names(self):
        data = graph(DRAW, use(), edges=[("draw:image", "clean:image")])
        before = copy.deepcopy(data)
        made = stages(data)
        self.assertEqual(list(made), ["draw", "cut", "pixels"])
        self.assertEqual(made["cut"].inputs, {"image": "draw:image"})
        self.assertEqual(data, before)

    def test_a_second_use_is_named_after_its_node(self):
        made = stages(
            graph(DRAW, use(), use("again"), edges=[("draw:image", "clean:image"), ("clean:image", "again:image")])
        )
        self.assertEqual(list(made), ["draw", "cut", "pixels", "again.cut", "again.pixels"])
        self.assertEqual(made["again.cut"].inputs, {"image": "pixels:image"})

    def test_each_use_has_its_own_settings(self):
        made = stages(
            graph(
                DRAW,
                use(params={"canvas": 32}),
                use("again", params={"canvas": 48}),
                edges=[("draw:image", "clean:image"), ("draw:image", "again:image")],
            )
        )
        self.assertEqual((made["pixels"].params["canvas"], made["again.pixels"].params["canvas"]), (32, 48))

    def test_a_muted_use_runs_nothing_of_it(self):
        made = stages(graph(DRAW, use(mode="mute"), edges=[("draw:image", "clean:image")]))
        self.assertEqual(list(made), ["draw"])

    def test_a_bypassed_use_hands_on_its_input(self):
        made = stages(
            graph(
                DRAW,
                use(mode="bypass"),
                {"id": "look", "type": "image.report"},
                edges=[("draw:image", "clean:image"), ("clean:image", "look:image")],
            )
        )
        self.assertEqual(list(made), ["draw", "look"])
        self.assertEqual(made["look"].inputs, {"image": "draw:image"})

    def test_one_subgraph_can_use_another(self):
        twice = {
            "nodes": [use("first"), use("second")],
            "edges": [edge("first:image", "second:image")],
            "inputs": [{"name": "image", "to": [{"node": "first", "port": "image"}]}],
            "outputs": [{"name": "image", "node": "second", "port": "image"}],
        }
        data = graph(
            DRAW,
            {"id": "twice", "type": "subgraph.twice"},
            edges=[("draw:image", "twice:image")],
            subgraphs={"clean": CLEAN, "twice": twice},
            main="twice:image",
        )
        made = stages(data)
        self.assertEqual(list(made), ["draw", "cut", "pixels", "second.cut", "second.pixels"])
        self.assertEqual(made["second.cut"].inputs, {"image": "pixels:image"})
        self.assertEqual(workflow.compile_workflow(data).main_artifact, "second.pixels:image")
        self.assertEqual(workflow.node_stages(data, "twice"), ["cut", "pixels", "second.cut", "second.pixels"])

    def test_running_up_to_it_runs_all_of_it(self):
        data = graph(
            DRAW,
            use(),
            {"id": "look", "type": "image.report"},
            edges=[("draw:image", "clean:image"), ("clean:image", "look:image")],
        )
        self.assertEqual(list(stages(data, until="clean")), ["draw", "cut", "pixels"])

    def test_what_cannot_be_is_said(self):
        itself = {"nodes": [{"id": "in", "type": "subgraph.itself"}], "edges": []}
        for data, problem in (
            (graph({"id": "x", "type": "subgraph.none"}), "no subgraph 'none'"),
            (graph({"id": "x", "type": "subgraph.itself"}, subgraphs={"itself": itself}), "contains itself"),
            (graph(DRAW, use(params={"nope": 1}), edges=[("draw:image", "clean:image")]), "no setting 'nope'"),
            (graph(use()), "node cut: nothing is connected to image"),
            (graph(DRAW, use(), edges=[("draw:image", "clean:nope")]), "no such node"),
        ):
            with self.subTest(problem), self.assertRaisesRegex(PlanError, problem):
                workflow.compile_workflow(data)

    def test_an_input_asked_for_inside_is_the_workflows(self):
        inner = copy.deepcopy(CLEAN)
        inner["nodes"][1]["params"] = {"canvas": {"input": "canvas"}}
        data = graph(
            DRAW, use(), edges=[("draw:image", "clean:image")], subgraphs={"clean": inner}, inputs={"canvas": {}}
        )
        params = workflow.run_params(data, {}, {"canvas": 96}, {"name": "crate"})
        made = {s.id: s for s in workflow.compile_workflow(data).build(params)}
        self.assertEqual(made["pixels"].params["canvas"], 96)


if __name__ == "__main__":
    unittest.main()
