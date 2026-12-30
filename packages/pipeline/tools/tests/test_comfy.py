"""`comfy.run` against a stand-in ComfyUI on a real local port. No ComfyUI is needed."""

import json
import os
import tempfile
import threading
import unittest
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from tools.core import comfy, pipeline, workflow
from tools.core.assets import Library
from tools.core.comfy import client
from tools.core.comfy.prepare import prepare
from tools.core.providers import default_registry

PNG = b"\x89PNG\r\n\x1a\nstand-in"
PROMPT_ID = "11111111-2222-3333-4444-555555555555"
API = {
    "3": {"class_type": "KSampler", "inputs": {"seed": 1, "steps": 20, "positive": ["6", 0]}},
    "4": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "model.safetensors"}},
    "6": {"class_type": "CLIPTextEncode", "inputs": {"text": "", "clip": ["4", 1]}},
    "9": {"class_type": "SaveImage", "inputs": {"images": ["3", 0], "filename_prefix": "x"}},
    "10": {"class_type": "LoadImage", "inputs": {"image": "example.png"}},
}
SETTINGS = {"workflow": "castle", "prompt": "a castle", "prompt_to": "6.text", "settings": "3.steps = 4"}


class FakeComfy(BaseHTTPRequestHandler):
    """The routes the client uses; `state` is what a test sets and reads."""

    state: dict = {}

    def log_message(self, *args):
        pass

    def _send(self, body, status=200):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path, _, query = self.path.removeprefix("/api").partition("?")
        if path == "/system_stats":
            self._send({"system": {"comfyui_version": "test"}})
        elif path.startswith("/object_info/"):
            name = urllib.parse.unquote(path.rpartition("/")[2])
            self._send({name: {"api_node": name == "PaidNode"}} if name != "Missing" else {})
        elif path == f"/history/{PROMPT_ID}":
            self._send({PROMPT_ID: self.state["history"]})
        elif path == "/view":
            self.state["viewed"] = urllib.parse.parse_qs(query)
            self._send(PNG)
        else:
            self._send({}, 404)

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        if self.path == "/api/upload/image":
            self.state["uploaded"] = body
            self._send({"name": "given.png", "subfolder": "", "type": "input"})
        elif self.path == "/api/prompt":
            self.state["sent"] = json.loads(body)["prompt"]
            self._send(*self.state.get("answer", ({"prompt_id": PROMPT_ID, "node_errors": {}}, 200)))
        else:
            self._send({})


def done():
    return {"status": {"status_str": "success", "messages": []},
            "outputs": {"9": {"images": [{"filename": "x_1.png", "subfolder": "", "type": "output"}]}}}


class ComfyTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        server = ThreadingHTTPServer(("127.0.0.1", 0), FakeComfy)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        FakeComfy.state = {"history": done()}
        env = {"APOLLO_COMFY": str(self.root / "comfy"), "APOLLO_NODE_APPROVALS": str(self.root / "ok.json"),
               "APOLLO_NODES": str(self.root / "nodes"),
               "APOLLO_COMFY_URL": f"http://127.0.0.1:{server.server_address[1]}"}
        patcher = mock.patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(comfy.WORKFLOWS.clear)
        self.write(API)

    def write(self, data, name="castle"):
        folder = self.root / "comfy"
        folder.mkdir(exist_ok=True)
        (folder / f"{name}.json").write_text(json.dumps(data), "utf-8")
        workflow.load_packs(None)

    def approve(self):
        found = comfy.WORKFLOWS["castle"]
        comfy.approve(found, found.hash)

    def graph(self, **params):
        return {"schema": "apollo.workflow/1", "id": "t",
                "nodes": [{"id": "make", "type": "comfy.run", "params": {**SETTINGS, **params}}], "edges": []}

    def run_graph(self, data):
        library = Library(self.root / "library")
        self.asset = library.create("Castle", category="other")["id"]
        version = library.new_version(self.asset, "workflow-t", {})["version"]
        return pipeline.run(library, self.asset, version, workflow.compile_workflow(data), default_registry(),
                            log=lambda line: None)

    def test_an_approved_workflow_makes_a_version(self):
        self.approve()
        record = self.run_graph(self.graph(seed=7))
        self.assertEqual(record["status"], "completed", record.get("error"))
        sent = FakeComfy.state["sent"]
        self.assertEqual((sent["6"]["inputs"]["text"], sent["3"]["inputs"]["seed"], sent["3"]["inputs"]["steps"]),
                         ("a castle", 7, 4))
        [art] = record["artifacts"].values()
        path = Library(self.root / "library").version_dir(self.asset, record["version"]) / art["path"]
        self.assertEqual(path.read_bytes(), PNG)
        self.assertEqual(art["licence"]["classification"], "unknown")

    def test_a_connected_picture_is_uploaded_and_put_in_its_input(self):
        self.approve()
        (self.root / "in.png").write_bytes(PNG)
        data = self.graph(images_to="10.image")
        data["nodes"].append({"id": "source", "type": "file.picture", "params": {"path": str(self.root / "in.png")}})
        data["edges"].append({"source": "source", "sourcePort": "image", "target": "make", "targetPort": "image_1"})
        record = self.run_graph(data)
        self.assertEqual(record["status"], "completed", record.get("error"))
        self.assertIn(PNG, FakeComfy.state["uploaded"])
        self.assertEqual(FakeComfy.state["sent"]["10"]["inputs"]["image"], "given.png")

    def test_nothing_runs_until_approved_and_a_change_asks_again(self):
        with self.assertRaisesRegex(ValueError, "approve the ComfyUI workflow"):
            workflow.compile_workflow(self.graph()).build({})
        self.approve()
        workflow.compile_workflow(self.graph()).build({})
        self.write({**API, "11": {"class_type": "PreviewImage", "inputs": {}}})
        with self.assertRaisesRegex(ValueError, "approve the ComfyUI workflow"):
            workflow.compile_workflow(self.graph()).build({})

    def test_the_editor_offers_the_workflows(self):
        self.assertEqual(workflow.node_types()["comfy.run"]["params"]["workflow"]["choices"], ["castle"])

    def test_paid_and_missing_nodes_are_refused_before_anything_is_sent(self):
        for name, said in (("PaidNode", "paid API node"), ("Missing", "no node Missing")):
            self.write({**API, "11": {"class_type": name, "inputs": {}}})
            self.approve()
            record = self.run_graph(self.graph())
            self.assertEqual(record["status"], "failed")
            self.assertIn(said, record["error"])
            self.assertNotIn("sent", FakeComfy.state)

    def test_what_comfyui_says_went_wrong_is_the_error(self):
        self.approve()
        FakeComfy.state["history"] = {"status": {"status_str": "error", "messages": [
            ["execution_error", {"node_type": "KSampler", "exception_message": "out of memory"}]]}}
        self.assertIn("out of memory", self.run_graph(self.graph())["error"])
        FakeComfy.state["answer"] = ({"error": {"message": "invalid"}, "node_errors": {
            "3": {"class_type": "KSampler", "errors": [{"message": "value not in list"}]}}}, 400)
        self.assertIn("value not in list", self.run_graph(self.graph())["error"])

    def test_files_that_cannot_run_say_why(self):
        self.write({"nodes": [], "links": []}, "editor")
        self.write({"1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "old.ckpt"}}}, "old")
        self.assertIn("Export (API)", comfy.WORKFLOWS["editor"].problem)
        self.assertIn("safetensors", comfy.WORKFLOWS["old"].problem)
        with self.assertRaisesRegex(ValueError, "changed since"):
            comfy.approve(comfy.WORKFLOWS["castle"], "0" * 64)

    def test_only_this_computer(self):
        with mock.patch.dict(os.environ, {"APOLLO_COMFY_URL": "http://example.com:8188"}):
            with self.assertRaisesRegex(RuntimeError, "on this computer"):
                client.address()


class PrepareTest(unittest.TestCase):
    def test_what_does_not_fit_the_workflow_is_refused(self):
        for params, pictures, said in (
            ({"prompt": "x"}, [], "prompt_to"),
            ({"prompt": "x", "prompt_to": "6.words"}, [], "no input"),
            ({"settings": "3.positive = 1"}, [], "connected"),
            ({"settings": "3.steps"}, [], "write a setting"),
            ({}, ["a.png"], "images_to"),
        ):
            with self.assertRaisesRegex(ValueError, said):
                prepare(API, params, pictures)

    def test_the_seed_goes_to_every_seed_unless_named(self):
        self.assertEqual(prepare(API, {"seed": 5}, [])["3"]["inputs"]["seed"], 5)
        self.assertEqual(API["3"]["inputs"]["seed"], 1)


if __name__ == "__main__":
    unittest.main()
