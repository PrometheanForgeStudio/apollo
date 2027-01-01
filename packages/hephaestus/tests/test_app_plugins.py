"""What an installed app plugin adds to the engine, and that only approved files are used."""

import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from hephaestus import app_plugins, nodes, workflow
from hephaestus.components.installer import catalog
from hephaestus.providers import default_registry

PACK = '''import apollo


class Text(apollo.Node):
    INPUT_TYPES = {"required": {"text": ("STRING", {"default": "a"})}}
    RETURN_TYPES = ("WORDS",)

    def run(self, text):
        return (text,)
'''

MODELS = '''from .words import ID

from hephaestus.components.model import Component
from hephaestus.providers.contract import Capability, Provider, ProviderStatus, Requirements


class Plugged(Provider):
    id = ID
    name = "Plugged"
    kind = "local-process"
    homepage = "https://example.com"
    requirements = Requirements()
    licences = []
    capabilities = [Capability("image.upscale", "Upscale", inputs={}, outputs={})]

    def detect(self):
        return ProviderStatus(False, missing=["nothing installs it"])

    def run(self, ctx):
        raise NotImplementedError


PROVIDERS = (Plugged,)
ROWS = ((10_000, lambda: Component(ID, "Plugged", "model", "a test", "MIT", "https://example.com")),)
'''

GRAPH = {"label": "Say it", "category": "other", "description": "Says a word.", "nodes": []}


class AppPluginTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        env = {
            "APOLLO_PLUGIN_DIR": str(self.root),
            "APOLLO_NODES": str(self.root / "no-nodes"),
            "APOLLO_NODE_APPROVALS": str(self.root / "ok"),
        }
        patcher = mock.patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(lambda: (nodes.PACKS.clear(), workflow.register_packs([])))

    def install(self, name="hello", requires=()):
        """A plugin as the app leaves one: its files, and the record of what was approved."""
        manifest = {
            "name": name,
            "requires": [{"name": n, "version": "1.0.0"} for n in requires],
            "engine": {"nodes": "nodes", "models": "models", "workflows": "workflows"},
        }
        files = {
            "plugin.json": json.dumps(manifest),
            "nodes/words/nodes.py": PACK,
            "models/__init__.py": MODELS,
            "models/words.py": f"ID = '{name}-model'",
            "workflows/say.json": json.dumps(GRAPH),
        }
        for path, text in files.items():
            (self.root / name / path).parent.mkdir(parents=True, exist_ok=True)
            (self.root / name / path).write_bytes(text.encode())
        hashes = {path: hashlib.sha256(text.encode()).hexdigest() for path, text in files.items()}
        record = {"hash": hashlib.sha256(json.dumps(hashes).encode()).hexdigest(), "files": hashes}
        (self.root / f"{name}.json").write_text(json.dumps(record))

    def test_an_approved_plugin_adds_nodes_models_downloads_and_templates(self):
        self.install()
        workflow.load_packs(None)
        self.assertIn("custom.words.Text", workflow.node_types())
        self.assertTrue(nodes.approved(nodes.PACKS["words"]))  # with the plugin, not on its own
        self.assertIn("hello-model", [p.id for p in default_registry().all()])
        self.assertIn("hello-model", [c.id for c in catalog()])
        self.assertEqual(app_plugins.templates()["hello-say"][:3], ("other", "Say it", "Says a word."))
        self.assertEqual(list(self.root.rglob("*.pyc")), [])

    def test_changed_files_are_not_used(self):
        self.install()
        (self.root / "hello" / "extra.py").write_text("raise SystemExit")
        workflow.load_packs(None)
        self.assertEqual(app_plugins.approved(), ())
        self.assertNotIn("words", nodes.PACKS)
        self.assertNotIn("hello-model", [p.id for p in default_registry().all()])

    def test_a_pack_changed_after_the_plugin_was_read_is_not_approved(self):
        self.install()
        workflow.load_packs(None)
        pack = nodes.PACKS["words"]
        (pack.path / "nodes.py").write_text(PACK + "# changed\n")
        self.assertFalse(nodes.approved(pack))

    def test_without_what_it_needs_it_is_left_out(self):
        self.install("addon", requires=["hello"])
        self.assertEqual(app_plugins.approved(), ())
        self.install()
        self.assertEqual([p.name for p in app_plugins.approved()], ["addon", "hello"])

    def test_a_models_package_that_fails_stops_nothing(self):
        self.install()
        self.approve_again("models/__init__.py", "raise RuntimeError('broken')")
        self.assertNotIn("hello-model", [p.id for p in default_registry().all()])

    def test_a_provider_that_leaves_something_out_is_not_registered(self):
        self.install()
        self.approve_again("models/__init__.py", MODELS.replace("    licences = []\n", ""))
        self.assertNotIn("hello-model", [p.id for p in default_registry().all()])
        catalog()  # the Downloads tab still lists

    def approve_again(self, path, text):
        record = json.loads((self.root / "hello.json").read_text())
        (self.root / "hello" / path).write_bytes(text.encode())
        record["files"][path] = hashlib.sha256(text.encode()).hexdigest()
        record["hash"] = hashlib.sha256(text.encode()).hexdigest()
        (self.root / "hello.json").write_text(json.dumps(record))


if __name__ == "__main__":
    unittest.main()
