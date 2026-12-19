"""Tests for what Apollo relies on: the output recorder, the studio CLI and the permission server."""

from __future__ import annotations

import io
import json
import os
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from tools.lib import outputs
from tools.studio import StudioError, _relative
from tools.studio import mcp


class RecorderTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name).resolve()
        self.repo = root / "repo"
        self.job = root / "job"
        (self.repo / "source-assets" / "out").mkdir(parents=True)
        self.job.mkdir()
        patcher = mock.patch.object(outputs, "REPO_ROOT", lambda: self.repo)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.tmp.cleanup)
        self.rec = outputs.Recorder(self.job, start=time.time() - 5)

    def recorded(self) -> list[str]:
        file = self.job / "outputs.txt"
        return file.read_text().split() if file.exists() else []

    def test_writes_and_renames_are_recorded_once(self):
        target = self.repo / "source-assets" / "out" / "a.png"
        self.rec.hook("open", (str(target), "wb", os.O_WRONLY))
        self.rec.hook("open", (str(target), "w", os.O_WRONLY))
        self.rec.hook("os.replace", (str(target) + ".tmp", str(self.repo / "source-assets" / "out" / "b.glb"), None, None))
        self.assertEqual(self.recorded(), ["source-assets/out/a.png", "source-assets/out/b.glb"])

    def test_reads_and_outside_files_are_not(self):
        self.rec.hook("open", (str(self.repo / "source-assets" / "x.json"), "r", os.O_RDONLY))
        self.rec.hook("open", ("/etc/hosts", "w", os.O_WRONLY))
        self.rec.hook("open", (str(self.repo / "studio" / ".data" / "x"), "w", os.O_WRONLY))
        self.assertEqual(self.recorded(), [])

    def test_files_made_by_subprocesses_are_found_at_the_end(self):
        out = self.repo / "source-assets" / "out"
        self.rec.hook("subprocess.Popen", ("blender", ["blender", "-b", "--", str(out / "model.glb")], None, None))
        (out / "model.glb").write_bytes(b"glb")
        (out / "model_sheet.png").write_bytes(b"png")
        old = out / "old.png"
        old.write_bytes(b"old")
        os.utime(old, (time.time() - 3600, time.time() - 3600))
        self.rec.finish()
        self.assertEqual(sorted(self.recorded()), ["source-assets/out/model.glb", "source-assets/out/model_sheet.png"])

    def test_install_does_nothing_outside_the_studio(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(outputs.install())


class StudioCliTest(unittest.TestCase):
    def test_paths_must_exist_inside_the_repository(self):
        self.assertEqual(_relative(["CLAUDE.md"]), ["CLAUDE.md"])
        with self.assertRaises(StudioError):
            _relative(["/etc/hosts"])
        with self.assertRaises(StudioError):
            _relative(["no-such-file.png"])

    def test_parser_has_the_subcommands(self):
        from tools.lib.cli import build_parser
        args = build_parser().parse_args(["studio", "run", "--wait", "model", "status"])
        self.assertEqual((args.studio_cmd, args.words, args.wait), ("run", ["model", "status"], True))


class PermissionServerTest(unittest.TestCase):
    def test_allow_and_deny(self):
        answers = iter([{"id": "e1"}, {"id": "e1"}, {"id": "e1", "answer": {"allow": True}}])
        with mock.patch.object(mcp, "call", side_effect=lambda *a, **k: next(answers)), \
                mock.patch.object(mcp, "thread_id", return_value="t"):
            self.assertEqual(mcp.decide("Bash", {"command": "ls"}, poll=0),
                             {"behavior": "allow", "updatedInput": {"command": "ls"}})
        answers = iter([{"id": "e2"}, {"id": "e2", "answer": {"allow": False, "text": "not now"}}])
        with mock.patch.object(mcp, "call", side_effect=lambda *a, **k: next(answers)), \
                mock.patch.object(mcp, "thread_id", return_value="t"):
            self.assertEqual(mcp.decide("Bash", {}, poll=0), {"behavior": "deny", "message": "not now"})

    def test_studio_down_means_deny(self):
        with mock.patch.object(mcp, "call", side_effect=StudioError("refused")), \
                mock.patch.object(mcp, "thread_id", return_value="t"):
            self.assertEqual(mcp.decide("Bash", {})["behavior"], "deny")

    def test_protocol(self):
        requests = "\n".join(json.dumps(r) for r in [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "nope"},
        ]) + "\n"
        out = io.StringIO()
        with mock.patch("sys.stdin", io.StringIO(requests)), redirect_stdout(out):
            mcp.main()
        replies = [json.loads(line) for line in out.getvalue().splitlines()]
        self.assertEqual([r["id"] for r in replies], [1, 2, 3])
        self.assertEqual(replies[0]["result"]["protocolVersion"], "2025-06-18")
        self.assertEqual(replies[1]["result"]["tools"][0]["name"], "approve")
        self.assertIn("error", replies[2])


if __name__ == "__main__":
    unittest.main()
