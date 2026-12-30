"""The agent node: what it asks the app for, what it takes back, and the text wired between nodes."""

import json
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path

from tools.core.pipeline import PlanError
from tools.core.providers.agent import Agent
from tools.core.providers.contract import StageContext
from tools.core.workflow.compiler import compile_workflow
from tools.core.workflow.editor import node_types


def graph(nodes, edges=()):
    return {"schema": "apollo.workflow/1", "id": "t", "nodes": nodes,
            "edges": [{"source": s, "sourcePort": o, "target": t, "targetPort": p} for s, o, t, p in edges]}


WRITE = {"id": "value", "type": "text.value", "params": {"text": "a red crate"}}


class CompileTest(unittest.TestCase):
    def test_a_wire_gives_a_prompt_and_context_is_optional(self):
        alone = compile_workflow(graph([{"id": "run", "type": "agent.run", "params": {"prompt": "hi"}}]))
        self.assertEqual(alone.build({})[0].inputs, {})
        stages = compile_workflow(graph(
            [WRITE, {"id": "run", "type": "agent.run", "params": {"instructions": "Be brief."}},
             {"id": "generate", "type": "image.generate", "params": {"prompt": "A sprite of {}."}}],
            [("value", "text", "run", "prompt"), ("value", "text", "run", "context_1"),
             ("run", "text", "generate", "prompt")])).build({})
        _, run, draw = stages
        self.assertEqual(run.inputs, {"prompt": "value:text", "context_1": "value:text"})
        self.assertEqual(run.wired, {"prompt": "{}"})
        self.assertEqual(draw.wired, {"prompt": "A sprite of {}."})

    def test_a_prompt_is_needed_and_a_script_is_not_wirable(self):
        with self.assertRaisesRegex(PlanError, "prompt is required"):
            compile_workflow(graph([{"id": "run", "type": "agent.run"}]))
        self.assertNotIn("script", node_types()["mesh.build"]["inputs"])
        self.assertEqual(node_types()["agent.run"]["inputs"]["prompt"], "text|string")


class ProviderTest(unittest.TestCase):
    def run_stage(self, reply, make=()):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            job, work = root / "job", root / "work"
            job.mkdir(), work.mkdir()
            context = root / "brief.txt"
            context.write_text("brief")
            seen = {}

            def app():
                request = job / "agent-run.request.json"
                while not request.is_file():
                    time.sleep(0.05)
                seen.update(json.loads(request.read_text()))
                for name in make:
                    Path(seen["out"], name).write_bytes(b"x")
                (job / "agent-run.response.json").write_text(json.dumps(reply))

            os.environ["STUDIO_JOB_DIR"] = str(job)
            self.addCleanup(os.environ.pop, "STUDIO_JOB_DIR", None)
            threading.Thread(target=app, daemon=True).start()
            out = Agent().run(StageContext("run", "agent.run", work, {"context_1": context},
                                           {"prompt": "go", "model": "m"}, work / "log.txt", lambda: False, 20))
            return seen, out, (work / "reply.md").read_text()

    def test_the_reply_and_the_files_it_made(self):
        seen, out, text = self.run_stage({"ok": True, "text": "done", "model": "m"}, ("b.png", "a.png", "c.glb"))
        self.assertEqual((seen["prompt"], seen["model"], len(seen["files"])), ("go", "m", 1))
        self.assertEqual(text, "done")
        self.assertEqual(out.artifacts["image"].name, "a.png")
        self.assertEqual(out.kinds["mesh"], "mesh.glb")

    def test_running_out_of_time_says_when_it_was_waiting_for_a_person(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "agent-run.waiting.json").write_text("{}")
            os.environ["STUDIO_JOB_DIR"] = tmp
            self.addCleanup(os.environ.pop, "STUDIO_JOB_DIR", None)
            ctx = StageContext("run", "agent.run", Path(tmp), {}, {"prompt": "go"}, Path(tmp, "log.txt"),
                               lambda: False, 1)
            with self.assertRaisesRegex(RuntimeError, "waiting for your approval"):
                Agent().run(ctx)

    def answering(self, replies, **shape):
        """Run the node against an app that gives these replies in turn; what it was asked."""
        asked = []
        with tempfile.TemporaryDirectory() as tmp:
            work, job = Path(tmp) / "work", Path(tmp) / "job"
            work.mkdir()
            job.mkdir()

            def app():
                request, response = job / "agent-run.request.json", job / "agent-run.response.json"
                for reply in replies:
                    while not request.is_file() or response.is_file():
                        time.sleep(0.05)
                    asked.append(json.loads(request.read_text()))
                    response.write_text(json.dumps({"ok": True, "text": reply}))

            os.environ["STUDIO_JOB_DIR"] = str(job)
            self.addCleanup(os.environ.pop, "STUDIO_JOB_DIR", None)
            threading.Thread(target=app, daemon=True).start()
            out = Agent().run(StageContext("run", "agent.run", work, {}, {"prompt": "go", **shape},
                                           work / "log.txt", lambda: False, 20))
            return asked, out, (work / "reply.md").read_text(encoding="utf-8")

    def test_a_choice_comes_out_as_written_in_the_list(self):
        asked, _, text = self.answering(['"STONE".'], answer="choice", choices="wood\nstone")
        self.assertEqual(text, "stone")
        self.assertIn("exactly one of these lines", asked[0]["instructions"])

    def test_an_answer_that_does_not_fit_is_asked_for_once_more(self):
        asked, _, text = self.answering(["I would say stone.", "stone"], answer="choice", choices="wood\nstone")
        self.assertEqual((len(asked), text), (2, "stone"))
        self.assertIn("not accepted", asked[1]["instructions"])
        with self.assertRaisesRegex(RuntimeError, "does not fit"):
            self.answering(["maybe", "perhaps"], answer="choice", choices="wood\nstone")

    def test_json_is_checked_against_the_schema_and_comes_out_as_data(self):
        schema = json.dumps({"type": "object", "required": ["n"], "additionalProperties": False,
                             "properties": {"n": {"type": "integer"}}})
        asked, out, text = self.answering(['{"n": true}', '```json\n{"n": 3}\n```'], answer="json", schema=schema)
        self.assertEqual(json.loads(text), {"n": 3})
        self.assertIn("reply.n is not of type integer", asked[1]["instructions"])
        self.assertEqual(out.kinds["json"], "data.json")

    def test_a_shape_that_cannot_be_checked_is_refused_before_the_run(self):
        for params, why in (({"answer": "choice", "choices": "one"}, "at least two"),
                            ({"answer": "json", "schema": "{"}, "not JSON"),
                            ({"answer": "json", "schema": '{"minimum": 1}'}, "uses minimum")):
            node = {"id": "run", "type": "agent.run", "params": {"prompt": "hi", **params}}
            with self.assertRaisesRegex(Exception, why):
                compile_workflow(graph([node])).build({})

    def test_a_failure_is_the_stages(self):
        with self.assertRaisesRegex(RuntimeError, "no model"):
            self.run_stage({"ok": False, "error": "no model"})


if __name__ == "__main__":
    unittest.main()
