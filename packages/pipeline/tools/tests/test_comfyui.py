"""Tests for the ComfyUI provider security hardening (SECURITY.md §5).

No ComfyUI server is needed: urllib calls are mocked. These tests prove the
hardening rules (pinned custom nodes only, safetensors/GGUF models only,
no remote/API nodes) are enforced before anything is sent to ComfyUI.
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path
from unittest import mock

from tools.core.providers.comfyui import ComfyUI

WORKFLOWS_DIR = Path(__file__).resolve().parent.parent / "core" / "workflows"


class _FakeUrlopen:
    """Stand-in for urllib.request.urlopen in tests."""

    def __init__(self, payload_or_status):
        if isinstance(payload_or_status, dict):
            self._payload = payload_or_status
            self._status = 200
        else:
            self._payload = {}
            self._status = payload_or_status

    def read(self):
        return json.dumps(self._payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _patch_urlopen(payload_or_status):
    return mock.patch("urllib.request.urlopen", return_value=_FakeUrlopen(payload_or_status))


class ComfyUIHardeningTest(unittest.TestCase):
    """The hardening rules must pass valid workflows and reject violations."""

    def setUp(self):
        self.provider = ComfyUI()

    def assert_ok(self, workflow_name, workflow_json):
        try:
            self.provider._enforce_hardening(workflow_name, workflow_json)
        except RuntimeError as e:
            self.fail(f"_enforce_hardening raised unexpectedly: {e}")

    def assert_rejects(self, workflow_name, workflow_json, contains=""):
        with self.assertRaises(RuntimeError) as ctx:
            self.provider._enforce_hardening(workflow_name, workflow_json)
        if contains:
            self.assertIn(contains, str(ctx.exception))

    def test_default_workflow_passes(self):
        with open(WORKFLOWS_DIR / "default.json") as f:
            workflow = json.load(f)
        self.assert_ok("default", workflow)

    def test_unknown_workflow_uses_default_allowlist(self):
        workflow = {
            "1": {"inputs": {"ckpt_name": "model.safetensors"},
                  "class_type": "CheckpointLoaderSimple"},
        }
        self.assert_ok("no-such-workflow", workflow)

    def test_unlisted_custom_node_is_rejected(self):
        workflow = {
            "1": {"inputs": {"ckpt_name": "model.safetensors"},
                  "class_type": "CheckpointLoaderSimple"},
            "2": {"inputs": {"text": "hello", "clip": ["1", 1]},
                  "class_type": "CLIPTextEncode"},
            "3": {"inputs": {}, "class_type": "MaliciousCustomNode"},
        }
        self.assert_rejects("default", workflow, "unlisted custom node")

    def test_pinned_custom_node_is_allowed(self):
        workflow = {
            "1": {"inputs": {"ckpt_name": "model.safetensors"},
                  "class_type": "CheckpointLoaderSimple"},
            "2": {"inputs": {}, "class_type": "ComfyUI-Custom-Scripts"},
        }
        self.assert_ok("default", workflow)

    def test_pickle_model_extension_is_rejected(self):
        workflow = {
            "1": {"inputs": {"ckpt_name": "model.ckpt"},
                  "class_type": "CheckpointLoaderSimple"},
        }
        self.assert_rejects("default", workflow,
                            "not a .safetensors/.gguf model")

    def test_pt_model_extension_is_rejected(self):
        workflow = {
            "1": {"inputs": {"ckpt_name": "model.pt"},
                  "class_type": "CheckpointLoaderSimple"},
        }
        self.assert_rejects("default", workflow,
                            "not a .safetensors/.gguf model")

    def test_bin_model_extension_is_rejected(self):
        workflow = {
            "1": {"inputs": {"ckpt_name": "model.bin"},
                  "class_type": "CheckpointLoaderSimple"},
        }
        self.assert_rejects("default", workflow,
                            "not a .safetensors/.gguf model")

    def test_safetensors_model_passes(self):
        workflow = {
            "1": {"inputs": {"ckpt_name": "model.safetensors"},
                  "class_type": "CheckpointLoaderSimple"},
        }
        self.assert_ok("default", workflow)

    def test_gguf_model_passes(self):
        workflow = {
            "1": {"inputs": {"ckpt_name": "model.gguf"},
                  "class_type": "CheckpointLoaderSimple"},
        }
        self.assert_ok("default", workflow)

    def test_missing_class_type_is_rejected(self):
        workflow = {"1": {"inputs": {"ckpt_name": "model.safetensors"}}}
        self.assert_rejects("default", workflow, "no class_type")

    def test_node_not_a_dict_is_rejected(self):
        workflow = {"1": "not a dict"}
        self.assert_rejects("default", workflow, "is not an object")

    def test_builtin_node_with_pickle_model_is_rejected(self):
        # VAEDecode is built-in, so it passes the node check, but vae_name
        # with a .pickle extension is rejected.
        workflow = {
            "1": {"inputs": {"vae_name": "evil.pickle"}, "class_type": "VAEDecode"},
        }
        self.assert_rejects("default", workflow,
                            "not a .safetensors/.gguf model")


class ComfyUIWorkflowLoadingTest(unittest.TestCase):
    """Pinned workflow templates load and substitute correctly."""

    def setUp(self):
        self.provider = ComfyUI()

    def test_load_default_template(self):
        workflow = self.provider._load_workflow("default")
        self.assertIsInstance(workflow, dict)
        self.assertIn("1", workflow)
        self.assertEqual(workflow["1"]["class_type"], "CheckpointLoaderSimple")

    def test_load_missing_template_raises(self):
        with self.assertRaises(FileNotFoundError):
            self.provider._load_workflow("does-not-exist")

    def test_substitute_replaces_prompt_and_seed(self):
        workflow = self.provider._load_workflow("default")
        substituted = self.provider._substitute(workflow, "a blue dragon", 42)
        text = json.dumps(substituted)
        self.assertIn("a blue dragon", text)
        self.assertIn("42", text)
        self.assertNotIn("__PROMPT__", text)
        self.assertNotIn("__SEED__", text)


class ComfyUIDetectTest(unittest.TestCase):
    """detect() reports reachable/unreachable without side effects."""

    def setUp(self):
        self.provider = ComfyUI()

    def test_detect_reachable(self):
        with _patch_urlopen({"system_stats": {}}):
            status = self.provider.detect()
        self.assertTrue(status.installed)
        self.assertEqual(status.location, "http://127.0.0.1:8188")

    def test_detect_unreachable(self):
        with mock.patch("urllib.request.urlopen",
                        side_effect=ConnectionRefusedError("refused")):
            status = self.provider.detect()
        self.assertFalse(status.installed)
        self.assertIn("not reachable", status.message)


if __name__ == "__main__":
    unittest.main()
