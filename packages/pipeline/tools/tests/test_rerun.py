"""Run again from a stage, with the real engine and stages of Apollo's own."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tools.core import rerun
from tools.core.approvals import set_approval
from tools.core.assets import Library
from tools.core.pipeline import Pipeline, Stage, run
from tools.core.providers import StageOutput, default_registry


def write(state, ctx):
    out = ctx.work_dir / "out.txt"
    out.write_text(f"{ctx.params.get('word', '')} {state.record['version']}")
    return StageOutput({"out": out})


def build(p: dict) -> list[Stage]:
    return [Stage("make", builtin=write, params={"word": p.get("word", "a")}, approval="after"),
            Stage("clean", builtin=write, inputs={"in": "make:out"}, params={"word": p.get("clean", "a")}),
            Stage("pack", builtin=write, inputs={"in": "clean:out"}, approval="before")]


PIPE = Pipeline("toy", "Toy", "prop", "", [], build, "pack:out")


class RunFromStage(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.lib = Library(Path(tmp.name))
        self.registry = default_registry()
        self.asset = self.lib.create("Crate")["id"]
        self.first = self.version({})
        self.run_to_end(self.first)

    def version(self, params: dict, parent: str | None = None) -> str:
        return self.lib.new_version(self.asset, "toy", params, parent)["version"]

    def run_once(self, version: str) -> dict:
        return run(self.lib, self.asset, version, PIPE, self.registry, log=lambda m: None)

    def approve(self, version: str, stage: str, when: str) -> None:
        record = self.lib.get_version(self.asset, version)
        set_approval(record, stage, when, "approved")
        self.lib.save_version(record)

    def run_to_end(self, version: str) -> dict:
        self.run_once(version)
        self.approve(version, "make", "after")
        self.run_once(version)
        self.approve(version, "pack", "before")
        return self.run_once(version)

    def again(self, from_stage: str, params: dict) -> str:
        kept = rerun.kept_stages(self.lib, self.asset, self.first, from_stage, PIPE, params, self.registry)
        record = self.lib.new_version(self.asset, "toy", params, self.first)
        rerun.keep(self.lib, self.asset, self.first, record, kept)
        return record["version"]

    def test_earlier_stages_and_their_approvals_are_kept(self):
        second = self.again("clean", {"clean": "b"})
        record = self.run_once(second)
        # `make` was not run or asked about again; `pack` is asked about again.
        self.assertEqual(record["status"], "awaiting-approval")
        made = self.lib.version_dir(self.asset, second) / record["artifacts"]["make:out"]["path"]
        cleaned = self.lib.version_dir(self.asset, second) / record["artifacts"]["clean:out"]["path"]
        self.assertEqual((made.read_text(), cleaned.read_text()), (f"a {self.first}", f"b {second}"))
        self.assertNotIn("seconds", record["stages"]["make"])
        self.assertEqual(record["stages"]["pack"]["status"], "awaiting-approval")
        self.assertEqual(self.lib.get_version(self.asset, self.first)["status"], "completed")

    def test_changed_settings_or_files_of_a_kept_stage_refuse(self):
        with self.assertRaisesRegex(ValueError, "run from make"):
            self.again("clean", {"word": "z"})
        old = self.lib.get_version(self.asset, self.first)
        (self.lib.version_dir(self.asset, self.first) / old["artifacts"]["make:out"]["path"]).write_text("edited")
        with self.assertRaisesRegex(ValueError, "changed or are gone"):
            self.again("clean", {})
        self.assertEqual(len(self.lib.get(self.asset)["versions"]), 1)

    def test_a_stage_that_never_finished_cannot_be_skipped_over(self):
        waiting = self.version({})
        self.run_once(waiting)
        with self.assertRaisesRegex(ValueError, "did not finish"):
            rerun.kept_stages(self.lib, self.asset, waiting, "clean", PIPE, {}, self.registry)


if __name__ == "__main__":
    unittest.main()
