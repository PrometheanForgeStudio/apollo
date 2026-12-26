"""What the Studio relies on from the CLI: gate decisions, gate listings and readable refusals."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.core.approvals import PENDING, set_approval
from tools.core.assets import Library
from tools.core.pipeline import PlanError, plan
from tools.core.pipelines import get
from tools.core.providers import default_registry

ROOT = Path(__file__).resolve().parents[2]


class StudioCliTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        self.lib = Library(Path(self.tmp))

    def cli(self, *args):
        env = {**os.environ, "APOLLO_LIBRARY": self.tmp, "STUDIO_REPO_ROOT": self.tmp}
        done = subprocess.run([sys.executable, "-m", "tools", *args, "--json"], cwd=ROOT, env=env,
                              capture_output=True, text=True)
        return done.returncode, json.loads(done.stdout)

    def waiting(self):
        asset = self.lib.create("crate")
        record = self.lib.new_version(asset["id"], "prop-3d", {})
        record["status"] = "awaiting-approval"
        set_approval(record, "validate", "after", PENDING)
        self.lib.save_version(record)
        return asset["id"], record["version"]

    def test_rejecting_ends_the_version(self):
        asset, version = self.waiting()
        self.cli("asset", "approve", asset, version, "validate", "--reject")
        record = self.lib.get_version(asset, version)
        self.assertEqual((record["status"], record["stages"]["validate"]["status"]), ("rejected", "rejected"))

    def test_only_a_waiting_gate_can_be_decided(self):
        asset, version = self.waiting()
        code, out = self.cli("asset", "approve", asset, version, "nonsense", "--approve")
        self.assertEqual((code, out["ok"]), (1, False))
        self.cli("asset", "approve", asset, version, "validate", "--reject")
        code, _ = self.cli("asset", "approve", asset, version, "validate", "--approve")
        self.assertEqual(code, 1)

    def test_gates_of_older_versions_are_listed(self):
        asset, version = self.waiting()
        self.lib.new_version(asset, "prop-3d", {})
        _, out = self.cli("asset", "approvals", "--all")
        self.assertEqual([p["version"] for p in out["pending"]], [version])

    def test_unknown_asset_is_a_message_not_a_traceback(self):
        code, out = self.cli("asset", "show", "nope")
        self.assertEqual((code, out), (1, {"ok": False, "error": "not found: nope"}))

    def test_blank_name_is_refused(self):
        code, out = self.cli("asset", "new", "   ")
        self.assertEqual((code, out["ok"]), (1, False))

    def test_plan_explains_bad_or_missing_parameters(self):
        for params, words in (({"source": "import"}, "model file"),
                              ({"source": "image"}, "picture"),
                              ({"max_triangles": "abc"}, "max_triangles must be a number"),
                              ({"target_height_m": -1}, "above zero")):
            with self.subTest(params=params), self.assertRaisesRegex(PlanError, words):
                plan(get("prop-3d"), params, default_registry())

    def test_no_pipeline_overrides_the_assets_engine(self):
        for pipeline in ("prop-3d", "prop-3d-from-brief", "character-3d"):
            self.assertNotIn("engine", [p.name for p in get(pipeline).params])


if __name__ == "__main__":
    unittest.main()
