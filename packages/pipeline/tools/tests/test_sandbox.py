"""What a sandboxed program can and can't do. The real thing, so only where it exists."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.core import sandbox

PROBE = """
import json, os, socket, subprocess, sys
def can(f):
    try:
        f()
        return True
    except Exception:
        return False
inside, outside = sys.argv[1], sys.argv[2]
print(json.dumps({
    "write_inside": can(lambda: open(os.path.join(inside, "made"), "w")),
    "write_outside": can(lambda: open(os.path.join(outside, "made"), "w")),
    "read_outside": can(lambda: open(os.path.join(outside, "secret")).read()),
    "rewrite_kept": can(lambda: open(os.path.join(inside, "scripts", "001-a.py"), "w")),
    "connect": can(lambda: socket.create_connection((sys.argv[3], int(sys.argv[4])), 2)),
    "open_app": subprocess.run(["/usr/bin/open", "-g", "-a", "TextEdit"], capture_output=True).returncode == 0,
    "clipboard": subprocess.run(["/usr/bin/pbpaste"], capture_output=True).returncode == 0,
    "secret_env": "MY_API_KEY" in os.environ,
}))
"""


@unittest.skipUnless(sandbox.available(), "no sandbox on this system")
class SandboxTest(unittest.TestCase):
    def test_only_the_allowance(self):
        self._probe(window=False)

    def test_a_window_adds_no_reach(self):
        self._probe(window=True)

    def _probe(self, window):
        import socket
        with tempfile.TemporaryDirectory() as tmp, socket.create_server(("127.0.0.1", 0)) as server:
            inside, outside = Path(tmp) / "inside", Path(tmp) / "outside"
            (inside / "scripts").mkdir(parents=True)
            outside.mkdir()
            (outside / "secret").write_text("hidden")
            os.environ["MY_API_KEY"] = "x"
            self.addCleanup(os.environ.pop, "MY_API_KEY")
            python = shutil.which("python3", path="/usr/bin:/opt/homebrew/bin") or sys.executable
            argv = sandbox.command(
                [python, "-I", "-c", PROBE, str(inside), str(outside), "127.0.0.1", str(server.getsockname()[1])],
                read=[Path(sys.base_prefix)], write=[inside], keep=r"/scripts/[0-9][0-9][0-9]-[^/]*\.py$", window=window)
            done = subprocess.run(argv, capture_output=True, text=True, env=sandbox.environment(inside),
                                  cwd=inside, timeout=60)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual(json.loads(done.stdout), {
                "write_inside": True, "write_outside": False, "read_outside": False,
                "rewrite_kept": False, "connect": False, "open_app": False, "clipboard": False, "secret_env": False})


if __name__ == "__main__":
    unittest.main()
