"""Add-ons: planned before installed, pinned to a commit, and run as a prop's source."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.core import addons
from tools.core.providers import StageContext, default_registry
from tools.core.pipelines.builtin.prop_3d import prop3d_stages

MANIFEST = {"schema": 1, "id": "cube", "name": "Cube", "version": "1", "author": {"name": "t"}, "licence": "MIT",
            "summary": "a cube", "setup": [sys.executable, "-c", "open('setup-ran','w')"],
            "tools": [{"id": "build", "label": "Build", "hint": "h", "makes": "glb",
                       "inputs": [{"id": "size", "type": "number", "label": "Size", "max": 5}],
                       "run": [sys.executable, "make.py", "{out}", "{size}"]}]}
MAKE = "import sys, pathlib\npathlib.Path(sys.argv[1], 'x.glb').write_bytes(b'glTF' + sys.argv[2].encode())\n"


class AddOns(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        patcher = mock.patch.dict(os.environ, {"APOLLO_ADDONS_DIR": str(self.root / "addons")})
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("APOLLO_ADDONS_INDEX", None)
        repo = self.root / "repo"
        repo.mkdir()
        (repo / "addon.json").write_text(json.dumps(MANIFEST))
        (repo / "make.py").write_text(MAKE)
        git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false"]
        for args in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "x"]):
            subprocess.run([*git, *args], cwd=repo, check=True, capture_output=True)
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True).stdout.strip()
        self.source = f"{repo}@{head}"

    def test_the_plan_runs_nothing_and_yes_installs(self):
        planned = addons.add(self.source)
        self.assertFalse(planned["installed"])
        self.assertIn("runs code", planned["plan"]["warning"])
        self.assertEqual(addons.installed(), [])
        addons.add(self.source, confirm=True)
        self.assertEqual([a["id"] for a in addons.installed()], ["cube"])
        self.assertTrue((addons.folder() / "cube" / "setup-ran").is_file())
        addons.remove("cube")
        self.assertEqual(addons.installed(), [])

    def test_only_a_pinned_commit_or_a_listed_id(self):
        for source in (str(self.root / "repo"), "cube", "--upload-pack=x@" + "0" * 40, "ext::sh -c id@" + "0" * 40):
            with self.subTest(source), self.assertRaises(ValueError):
                addons.add(source)

    def test_its_tool_makes_the_mesh_and_leaves_an_unverified_record(self):
        addons.add(self.source, confirm=True)
        work = self.root / "work"
        work.mkdir()
        ctx = StageContext("source", "mesh.generate.addon", work, {},
                           {"addon": "cube", "tool": "build", "inputs": "size=2"}, self.root / "log",
                           lambda: False, 60)
        out = default_registry().get("addon").run(ctx)
        self.assertEqual(out.artifacts["mesh"].read_bytes(), b"glTF2")
        self.assertEqual(out.licences[0].classification, "unknown")
        ctx.params["inputs"] = "size=9"
        with self.assertRaisesRegex(ValueError, "at most 5"):
            default_registry().get("addon").run(ctx)

    def test_a_prop_can_start_from_an_add_on(self):
        stages = prop3d_stages({"name": "box", "source": "addon", "addon": "cube", "addon_tool": "build"})
        self.assertEqual((stages[0].provider, stages[0].params["addon"]), ("addon", "cube"))


if __name__ == "__main__":
    unittest.main()
