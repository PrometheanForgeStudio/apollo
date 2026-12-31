"""Custom node packs: read without running, approved before running, grouped when they share memory."""

import ast
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from hephaestus import nodes, pipeline, workflow
from hephaestus.assets import Library
from hephaestus.nodes import grouping
from hephaestus.providers import default_registry

PACK = '''import apollo
from pathlib import Path

Path(__file__).with_name("ran").touch() if False else None


class Text(apollo.Node):
    INPUT_TYPES = {"required": {"text": ("STRING", {"default": "a b"})}}
    RETURN_TYPES = ("WORDS",)

    def run(self, text):
        return (text.split(),)


class Picture(apollo.Node):
    INPUT_TYPES = {"required": {"words": ("WORDS",), "times": ("INT", {"default": 1, "min": 1, "max": 5})}}
    RETURN_TYPES = ("IMAGE",)

    def run(self, words, times):
        out = self.work_dir / "out.ppm"
        out.write_text(" ".join(words * times))
        return (out,)


class Copy(apollo.Node):
    INPUT_TYPES = {"required": {"image": ("IMAGE",)}, "optional": {"mode": (["a", "b"],)}}
    RETURN_TYPES = ("IMAGE",)

    def run(self, image, mode):
        out = self.work_dir / "copy.ppm"
        out.write_text(image.read_text() + mode)
        return (out,)
'''


def graph(*ids, edges=(), **params):
    types = {"text": "custom.words.Text", "picture": "custom.words.Picture", "copy": "custom.words.Copy"}
    return {"schema": "apollo.workflow/1", "id": "t",
            "nodes": [{"id": i, "type": types[i], "params": params.get(i, {})} for i in ids],
            "edges": [{"source": a, "sourcePort": b, "target": c, "targetPort": d} for a, b, c, d in edges]}


TWO = graph("text", "picture", edges=[("text", "words", "picture", "words")])
THREE = graph("text", "picture", "copy", edges=[("text", "words", "picture", "words"),
                                                  ("picture", "image", "copy", "image")])


class NodePackTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / "nodes" / "words"
        self.folder.mkdir(parents=True)
        (self.folder / "nodes.py").write_text(PACK, "utf-8")
        env = {"APOLLO_NODES": str(self.root / "nodes"), "APOLLO_NODE_APPROVALS": str(self.root / "ok.json")}
        patcher = mock.patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(lambda: (nodes.PACKS.clear(), workflow.register_packs([])))
        workflow.load_packs(None)

    def approve(self):
        pack = nodes.PACKS["words"]
        nodes.approve(pack, pack.hash)

    def run_graph(self, data):
        library = Library(self.root / "library")
        if not hasattr(self, "asset"):
            self.asset = library.create("Words", category="other")["id"]
        version = library.new_version(self.asset, "workflow-t", {})["version"]
        return pipeline.run(library, self.asset, version, workflow.compile_workflow(data), default_registry(),
                            log=lambda line: None)

    def test_listing_runs_no_code(self):
        (self.folder / "nodes.py").write_text("raise SystemExit('ran')\n" + PACK, "utf-8")
        workflow.load_packs(None)
        self.assertEqual(nodes.PACKS["words"].problem, "")
        self.assertIn("custom.words.Picture", workflow.node_types())

    def test_a_computed_attribute_is_a_problem_not_a_crash(self):
        (self.folder / "nodes.py").write_text(
            "import apollo\nclass A(apollo.Node):\n    RETURN_TYPES = tuple('x')\n", "utf-8")
        workflow.load_packs(None)
        self.assertIn("written out", nodes.PACKS["words"].problem)

    def test_nothing_runs_until_approved_and_a_change_asks_again(self):
        with self.assertRaisesRegex(ValueError, "approve the node pack"):
            workflow.compile_workflow(TWO).build({})
        self.approve()
        self.assertEqual(self.run_graph(TWO)["status"], "completed")
        with (self.folder / "nodes.py").open("a", encoding="utf-8") as f:
            f.write("# changed\n")
        workflow.load_packs(None)
        with self.assertRaisesRegex(ValueError, "approve the node pack"):
            workflow.compile_workflow(TWO).build({})

    def test_a_pack_changed_after_loading_does_not_run(self):
        self.approve()
        compiled = workflow.compile_workflow(TWO)
        stages = compiled.build({})
        (self.folder / "nodes.py").write_text(PACK + "# changed\n", "utf-8")
        compiled.build = lambda params: stages
        library = Library(self.root / "library")
        asset = library.create("Words", category="other")["id"]
        version = library.new_version(asset, "workflow-t", {})["version"]
        record = pipeline.run(library, asset, version, compiled, default_registry(), log=lambda line: None)
        self.assertEqual(record["status"], "failed")
        self.assertIn("changed or is not approved", record["error"])

    def test_approval_is_for_the_hash_that_was_shown(self):
        with self.assertRaisesRegex(ValueError, "changed since"):
            nodes.approve(nodes.PACKS["words"], "0" * 64)

    def test_memory_passes_between_nodes_and_the_result_is_reused(self):
        self.approve()
        first = self.run_graph(THREE)
        self.assertEqual(first["status"], "completed", first.get("error"))
        # The value in memory joins two nodes; the file between pictures does not.
        self.assertEqual(sorted(first["stages"]), ["copy", "text"])
        art = first["artifacts"]["copy:copy.image"]
        path = Library(self.root / "library").version_dir(self.asset, first["version"]) / art["path"]
        self.assertEqual(path.read_text(), "a ba")
        self.assertEqual(art["licence"]["classification"], "unknown")
        second = self.run_graph(THREE)
        self.assertEqual(second["stages"]["text"].get("from"), first["version"])
        self.assertEqual(workflow.node_stages(THREE, "picture"), ["text"])

    def test_settings_are_checked(self):
        self.approve()
        bad = graph("text", "picture", edges=[("text", "words", "picture", "words")], picture={"times": 9})
        with self.assertRaisesRegex(ValueError, "from 1 to 5"):
            workflow.compile_workflow(bad).build({})


class GroupingTest(unittest.TestCase):
    wires = {"a": {}, "b": {"in": ("a", "file")}, "c": {"in": ("b", "file"), "mem": ("a", "mem")}}

    def test_a_node_between_two_that_share_joins_them(self):
        found = grouping.groups(list("abc"), self.wires, lambda s, p: p == "mem", lambda n: True)
        self.assertEqual(found, [["a", "b", "c"]])

    def test_a_node_that_cannot_join_is_refused(self):
        with self.assertRaisesRegex(ValueError, "cannot run between"):
            grouping.groups(list("abc"), self.wires, lambda s, p: p == "mem", lambda n: n != "b")


class EngineStaysApartTest(unittest.TestCase):
    """Another app is to be built on the node engine, so it imports nothing of the game studio."""

    def test_imports(self):
        allowed = {"hephaestus.licensing", "hephaestus.profile", "hephaestus.trust", "hephaestus.nodes"}
        for path in Path(nodes.__file__).parent.glob("*.py"):
            for statement in ast.walk(ast.parse(path.read_text("utf-8"))):
                if isinstance(statement, ast.ImportFrom) and (statement.module or "").startswith("tools"):
                    self.assertIn(statement.module, allowed, path.name)


if __name__ == "__main__":
    unittest.main()
