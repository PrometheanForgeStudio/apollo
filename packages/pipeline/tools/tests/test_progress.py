import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from tools.core.assets import Library
from tools.core.pipeline import Pipeline, Stage, run
from tools.core.progress import History, Reporter, add_usual, diffusion_step, engine_step
from tools.core.providers import StageOutput, default_registry
from tools.core.storage import read_json, write_json

ENGINE = """[1/6] preprocess a.png
[3/6] shape SLAT flow (LR 512 -> upsample -> HR 1024 cascade)
      [flow] [....................]  0/8    0.0s  starting
      [flow] [####################]  8/8   16.0s  ~0s left
      [flow] [....................]  0/8    0.0s  starting
      [flow] [##########..........]  4/8  400.0s  ~400s left
[5/6] texture SLAT flow (HR 1024)
      [flow] [..........]  0/8    0.0s  starting
      [flow] [#####.....]  4/8  200.0s  ~200s left
"""


def version(root: Path, asset: str, seconds: float, started: str, stage="source", status="completed"):
    write_json(root / asset / "v0001" / "version.json", {
        "started_at": started,
        "plan": [{"id": stage, "capability": "mesh", "provider": "maker"}],
        "stages": {stage: {"status": status, "seconds": seconds}}})


class Parsers(unittest.TestCase):
    def test_engine(self):
        step = engine_step(ENGINE)
        self.assertEqual(step.detail, "part 5 of 6, step 4 of 8")
        self.assertAlmostEqual(step.fraction, 0.65 + 0.25 * 0.5)
        self.assertEqual(step.left_s, 200)
        self.assertEqual(engine_step("[4/6] shape decode\n").detail, "part 4 of 6")
        self.assertIsNone(engine_step("[0/6] Pixal3D single view\nggml_init\n"))

    def test_engine_never_goes_back_and_moves_with_every_step(self):
        """The two passes of a cascade restart their step count; the position must not."""
        lines = ENGINE.splitlines(keepends=True)
        seen = [step.fraction for n in range(1, len(lines) + 1) if (step := engine_step("".join(lines[:n])))]
        self.assertEqual(seen, sorted(seen))
        shape = ENGINE[:ENGINE.index("[5/6]")]
        self.assertAlmostEqual(engine_step(shape).fraction, 0.2 + 0.4 * (0.3 + 0.7 * 0.5))

    def test_diffusion_ignores_weight_loading(self):
        loading = "Loading weights: 100%|##| 754/754 [00:00<00:00]\n"
        self.assertIsNone(diffusion_step(loading))
        step = diffusion_step(loading + "  0%|  | 0/4 [00:00<?]\r 50%|# | 2/4 [00:10<00:09]")
        self.assertEqual((step.fraction, step.detail, step.left_s), (0.5, "step 2 of 4", 9))


class Estimates(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_usual_time(self):
        for n, seconds in enumerate((100, 300, 120)):
            version(self.root, f"a{n}", seconds, f"2026-01-0{n + 1}")
        version(self.root, "failed", 9000, "2026-01-05", status="failed")
        history = History(self.root)
        row = {"id": "source", "capability": "mesh", "provider": "maker"}
        self.assertEqual(history.usual(row), 120)
        self.assertEqual(history.usual({**row, "id": "other"}), 120)  # same tool
        self.assertIsNone(history.usual({**row, "provider": "new"}))
        self.assertEqual(history.usual({"id": "validate", "provider": "apollo"}), 0)

    def reporter(self):
        version(self.root, "a", 100, "2026-01-01")
        reporter = Reporter(self.root / "progress.json", History(self.root), interval_s=60)
        self.addCleanup(reporter.close)
        return reporter

    def test_estimate_then_longer_than_usual(self):
        reporter = self.reporter()
        row = {"id": "source", "title": "Make the mesh", "capability": "mesh", "provider": "maker"}
        reporter.stage(row, [], [row], True, self.root / "log", None)
        data = read_json(self.root / "progress.json")
        self.assertEqual(data["label"], "Stage 1 of 2: Make the mesh")
        self.assertAlmostEqual(data["remaining_s"], 200, delta=2)
        self.assertTrue(data["until_approval"])
        with mock.patch("tools.core.progress.time.monotonic", return_value=time.monotonic() + 500):
            late = reporter.snapshot()
        self.assertTrue(late["slow"])
        self.assertIsNone(late["remaining_s"])
        self.assertLessEqual(late["fraction"], 0.5)  # not past the stage it is in

    def test_the_tools_own_time_is_a_floor(self):
        reporter = self.reporter()
        (self.root / "log").write_text(ENGINE.replace("~200s left", "~250s left"))  # the stage usually takes 100
        row = {"id": "source", "capability": "mesh", "provider": "maker"}
        reporter.stage(row, [], [row], False, self.root / "log", engine_step)
        data = read_json(self.root / "progress.json")
        self.assertEqual((data["remaining_s"], data["at_least"]), (350, True))

    def test_the_bar_follows_the_tool_when_a_stage_overruns(self):
        reporter = self.reporter()
        log = self.root / "log"
        row = {"id": "source", "capability": "mesh", "provider": "maker"}
        log.write_text(ENGINE[:ENGINE.index("[5/6]")])
        reporter.stage(row, [], [], False, log, engine_step)
        with mock.patch("tools.core.progress.time.monotonic", return_value=time.monotonic() + 5000):
            before = reporter.snapshot()["fraction"]
            log.write_text(ENGINE)
            self.assertGreater(reporter.snapshot()["fraction"], before)

    def test_no_history_means_no_estimate(self):
        reporter = self.reporter()
        (self.root / "log").write_text(ENGINE)
        row = {"id": "source", "provider": "new", "capability": "mesh"}
        (self.root / "log").write_text(ENGINE.replace("  ~200s left", ""))
        reporter.stage(row, [], [], False, self.root / "log", engine_step)
        data = read_json(self.root / "progress.json")
        self.assertIsNone(data["remaining_s"])
        self.assertEqual(data["detail"], "part 5 of 6, step 4 of 8")
        self.assertEqual(data["fraction"], 0.775)


class PlanTimes(unittest.TestCase):
    def test_only_stages_that_took_a_while_here_say_a_time(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows = [{"id": "mesh", "capability": "mesh", "provider": "maker"},
                    {"id": "look", "capability": "look", "provider": "maker"},
                    {"id": "check", "capability": None, "provider": "apollo"},
                    {"id": "new", "capability": "new", "provider": "maker"}]
            write_json(Path(tmp) / "crate" / "v0001" / "version.json", {
                "plan": rows[:3], "stages": {"mesh": {"status": "completed", "seconds": 95.4},
                                             "look": {"status": "completed", "seconds": 0.2}}})
            add_usual(rows, Path(tmp))
            self.assertEqual([r.get("usual_s") for r in rows], [95, None, None, None])


class InARun(unittest.TestCase):
    def test_a_studio_run_writes_progress_and_a_terminal_run_does_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            job = root / "job"
            job.mkdir()
            lib = Library(root / "library")
            asset = lib.create("Box", "prop")
            params = {"name": "Box"}
            step = Stage("check", builtin=lambda state, ctx: StageOutput({}), title="Check")
            pipe = Pipeline("one-step", "One step", "test", "", [], lambda p: [step], "check:report")
            for env, expected in (({}, False), ({"STUDIO_JOB_DIR": str(job)}, True)):
                record = lib.new_version(asset["id"], pipe.id, params, None)
                with mock.patch.dict(os.environ, env):
                    if not env:
                        os.environ.pop("STUDIO_JOB_DIR", None)
                    run(lib, asset["id"], record["version"], pipe, default_registry(), log=lambda m: None)
                self.assertEqual((job / "progress.json").exists(), expected)
            self.assertIn("Stage 1 of", read_json(job / "progress.json")["label"])


if __name__ == "__main__":
    unittest.main()
