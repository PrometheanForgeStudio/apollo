"""UniRig, with every process faked: none of this says UniRig itself works."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from muse import pipelines
from hephaestus import procs
from hephaestus.components import installer as components
from hephaestus.providers import StageContext
from muse.models.unirig import install as setup
from muse.models.unirig import provider as unirig


def fake(argv, fail_at=None):
    """Write what each step is asked for; `fail_at` writes nothing, as upstream does on an error."""
    argv = [str(a) for a in argv]
    flags = dict(a.split("=", 1) for a in argv if a.startswith("--") and "=" in a)
    after = lambda name: Path(argv[argv.index(name) + 1])
    if "prep" in argv:
        step, out = "prep", after("--out") / "skin.glb"
    elif "src.data.extract" in argv:
        step, out = "extract", Path(flags["--input"]).with_suffix("") / "raw_data.npz"
    elif "run.py" in argv:
        step, out = Path(flags["--output"]).stem, Path(flags["--output"])
    elif "src.inference.merge" in argv:
        step, out = "merge", Path(flags["--output"])
    else:
        step, out = "rig", after("--out") / "character_rigged.glb"
    if step != fail_at:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b"x")


class RunTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name).resolve()
        (self.dir / "in.glb").write_bytes(b"glb")
        (self.dir / "work").mkdir()
        (self.dir / "log").write_text("")
        ready = mock.patch.object(unirig.UniRig, "_ready")
        ready.start()
        self.addCleanup(ready.stop)

    def run_rig(self, fail_at=None, **params):
        calls = []

        def run(argv, log, **kwargs):
            calls.append(([str(a) for a in argv], kwargs))
            fake(argv, fail_at)

        ctx = StageContext("rig", "mesh.rig", self.dir / "work", {"mesh": self.dir / "in.glb"}, params,
                           self.dir / "log", lambda: False)
        with mock.patch.object(procs, "run", side_effect=run):
            return unirig.UniRig().run(ctx), calls

    def test_the_steps_are_argument_lists_in_upstreams_order(self):
        out, calls = self.run_rig(body="quadruped", allow_missing="RightHand")
        self.assertEqual(out.metadata, {"rigger": "unirig"})
        argvs = [a for a, _ in calls]
        self.assertEqual(len(argvs), 7)
        self.assertIn("prep", argvs[0])
        self.assertIn(f"--task={unirig.SKELETON_TASK}", argvs[2])
        self.assertIn(f"--task={unirig.SKIN_TASK}", argvs[4])
        self.assertIn("--data_name=raw_data.npz", argvs[4])
        self.assertIn("src.inference.merge", argvs[5])
        self.assertFalse([a for a in argvs if a[0] in ("bash", "sh")])
        for argv, kwargs in calls[1:6]:
            self.assertEqual(kwargs["cwd"], setup.code_dir())
            self.assertEqual(kwargs["env"]["HF_HUB_OFFLINE"], "1")
        last = argvs[6]         # the same renaming as SkinTokens, on UniRig's output
        self.assertEqual(last[last.index("--raw") + 1], str(self.dir / "work" / "unirig" / "raw.glb"))
        self.assertEqual(last[last.index("--body") + 1], "quadruped")
        self.assertEqual(last[last.index("--allow-missing") + 1], "RightHand")

    def test_a_step_that_writes_nothing_is_a_failure(self):
        for step, said in (("skeleton", "the skeleton"), ("weights", "the skin weights"), ("merge", "merging")):
            with self.assertRaisesRegex(RuntimeError, f"UniRig: {said} wrote no"):
                self.run_rig(fail_at=step)


class MachineTests(unittest.TestCase):
    def test_it_asks_for_linux_and_cuda_and_says_it_is_unproven(self):
        req = unirig.UniRig.requirements
        self.assertEqual((req.os, req.accelerators, req.min_gpu_memory_gb), (("linux",), ("cuda",), 8))
        self.assertIn("Unproven", req.evidence)
        self.assertEqual([lic.classification for lic in unirig.UniRig.licences], ["conditional", "unknown"])

    def test_another_os_gets_a_row_that_says_so_and_cannot_install(self):
        with mock.patch.object(setup.sys, "platform", "darwin"):
            row = components.get("unirig")
            self.assertFalse(row.installable)
            self.assertIn("Linux with an NVIDIA card only", row.hint)
            with self.assertRaisesRegex(RuntimeError, "Linux"):
                setup.check_machine()

    def test_cards_that_cannot_run_it_are_refused_before_anything_downloads(self):
        with mock.patch.object(setup, "supported", return_value=True), \
                mock.patch.object(setup.gpu, "driver_cuda", return_value=(12, 8)), \
                mock.patch.object(setup.subprocess, "run") as run:
            for card in ("75", "120"):
                with mock.patch.object(setup.gpu, "compute_capability", return_value=card), \
                        self.assertRaisesRegex(RuntimeError, "Ampere"):
                    setup.setup()
        run.assert_not_called()

    def test_nothing_is_downloaded_without_yes(self):
        with mock.patch.object(setup, "setup") as install, mock.patch("sys.argv", ["unirig_setup"]):
            self.assertEqual(setup.main(), 1)
        install.assert_not_called()


class SelectionTests(unittest.TestCase):
    def build(self, **params):
        pipeline = pipelines.get("character-3d")
        return {s.id: s for s in pipeline.build({"source": "import", "path": "a.glb", **params})}

    def test_it_is_picked_where_skintokens_can_be(self):
        stages = self.build(**{"provider.rig": "unirig"}, body="quadruped", motions="idle,walk")
        self.assertEqual(stages["rig"].provider, "unirig")
        self.assertIn("animate", stages)

    def test_skintokens_stays_the_learned_default(self):
        self.assertEqual(self.build(body="quadruped")["rig"].provider, "skintokens")


if __name__ == "__main__":
    unittest.main()
