"""The engine's messages print wherever it is used, not only through the command line."""

import os
import subprocess
import sys
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"


class OutputTest(unittest.TestCase):
    def test_symbols_print_to_a_legacy_code_page(self):
        # What Windows gives a pipe; set here so every system checks it.
        env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0", "PYTHONPATH": str(SRC)}
        run = subprocess.run([sys.executable, "-c", "import hephaestus; print('\\u25b6 \\u2713')"],
                             capture_output=True, env=env)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stdout.decode("utf-8").strip(), "\u25b6 \u2713")
