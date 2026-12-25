"""`asset approvals --all` has to say which version waits: deciding a gate needs it."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.core.approvals import PENDING, set_approval
from tools.core.assets import Library


class PendingApprovalsCliTest(unittest.TestCase):
    def test_every_pending_gate_names_its_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            lib = Library(Path(tmp))
            asset = lib.create("crate")
            record = lib.new_version(asset["id"], "prop-3d", {})
            set_approval(record, "validate", "after", PENDING)
            lib.save_version(record)

            env = {**os.environ, "APOLLO_LIBRARY": tmp, "STUDIO_REPO_ROOT": tmp}
            out = subprocess.run(
                [sys.executable, "-m", "tools", "asset", "approvals", "--all", "--json"],
                cwd=Path(__file__).resolve().parents[2], env=env, capture_output=True, text=True, check=True,
            ).stdout

            self.assertEqual([p["version"] for p in json.loads(out)["pending"]], [record["version"]])


if __name__ == "__main__":
    unittest.main()
