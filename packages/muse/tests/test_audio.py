"""Music and sound effects: the sample edits, the synthesiser, the pipelines and ACE-Step's checks."""

from __future__ import annotations

import math
import os
import shutil
import tempfile
import unittest
from array import array
from pathlib import Path
from unittest import mock

from muse.models.acestep import install as acestep_setup
from muse.models.moss import install as moss_setup
from muse import pipelines, sound
from hephaestus.assets import Library
from hephaestus.pipeline import run
from hephaestus.providers import default_registry
from muse.providers.sfx_synth import PRESETS, render
from hephaestus.storage import read_json

FFMPEG = shutil.which("ffmpeg")


def tone(seconds: float, rate: int = 48000, hz: float = 440, level: float = 0.5) -> sound.Sound:
    return sound.Sound(array("h", (round(math.sin(2 * math.pi * hz * i / rate) * level * 32767)
                                   for i in range(int(seconds * rate)))), 1, rate)


class SoundTest(unittest.TestCase):
    def test_trim_cuts_the_silence_around_a_sound(self):
        quiet = array("h", [0] * 4800)
        padded = sound.Sound(quiet + tone(0.1).samples + quiet, 1, 48000)
        self.assertAlmostEqual(sound.trim_silence(padded).seconds, 0.11, delta=0.002)

    def test_trim_refuses_silence(self):
        with self.assertRaises(ValueError):
            sound.trim_silence(sound.Sound(array("h", [0] * 100), 1, 48000))

    def test_loop_is_whole_bars_when_the_tempo_is_known(self):
        self.assertEqual(sound.loop_length(40, 30, 120), (30.0, 15))
        self.assertEqual(sound.loop_length(20, 30, 120), (20.0, 10))
        self.assertEqual(sound.loop_length(20, 30, None), (20, None))
        with self.assertRaises(ValueError):
            sound.loop_length(1, 30, 60)

    def test_the_ending_fade_is_cut_before_looping(self):
        piece = sound.fade(tone(20), 0, 3)
        kept = sound.cut_intro_and_ending(piece)
        self.assertTrue(17 <= kept.seconds <= 19.5, kept.seconds)
        self.assertEqual(sound.cut_intro_and_ending(tone(20)).frames, 20 * 48000)

    def test_loop_joins_without_a_step(self):
        # A length that cuts the wave mid-cycle: a plain cut would click.
        source = tone(1.5, hz=437.3)
        cut = source.slice(0, 48017)
        self.assertFalse(sound.seam(cut)["clean"])
        looped = sound.make_loop(source, 48017, 4800)
        self.assertEqual(looped.frames, 48017)
        self.assertTrue(sound.seam(looped)["clean"], sound.seam(looped))


class SynthTest(unittest.TestCase):
    def test_every_preset_makes_a_sound_the_seed_repeats(self):
        for preset in PRESETS:
            data = render(preset, 5)
            self.assertGreater(max(map(abs, data)), 20000, preset)
            self.assertEqual(data, render(preset, 5), preset)
            self.assertNotEqual(data, render(preset, 6), preset)


class PlanTest(unittest.TestCase):
    def test_bad_settings_are_refused(self):
        for params in ({"source": "prompt"}, {"prompt": "x", "duration": "9999"}, {"source": "import"}):
            with self.assertRaises(ValueError, msg=params):
                pipelines.get("music").build(dict(params))
        with self.assertRaises(ValueError):
            pipelines.get("sfx").build({"preset": "nope"})

    def test_a_loop_asks_for_audio_past_its_end(self):
        make = pipelines.get("music").build({"prompt": "x", "duration": 30, "bpm": 120})[0]
        self.assertGreater(make.params["duration"], 32)
        once = pipelines.get("music").build({"prompt": "x", "duration": 30, "loop": "no"})[0]
        self.assertEqual(once.params["duration"], 30)

    def test_a_described_sound_goes_to_moss(self):
        stages = pipelines.get("sfx").build({"source": "prompt", "prompt": "rain on a roof", "variations": 2})
        made = [s for s in stages if s.id.startswith("generate")]
        self.assertEqual([s.provider for s in made], ["moss-sfx", "moss-sfx"])
        self.assertEqual(made[1].params["seed"], made[0].params["seed"] + 1)
        with self.assertRaises(ValueError):
            pipelines.get("sfx").build({"source": "prompt"})

    def test_moss_needs_its_environment_and_weights(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"APOLLO_MOSS_ENV": tmp}), \
                mock.patch.object(moss_setup, "supported", return_value=True):
            self.assertIn("its Python environment is not set up", moss_setup.missing())

    def test_ace_step_reports_what_is_missing(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"APOLLO_ACESTEP_DIR": tmp}):
            self.assertEqual(acestep_setup.missing(), ["ACE-Step is not installed"])


@unittest.skipUnless(FFMPEG, "ffmpeg not on PATH")
class PipelineTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.library = Library(self.tmp)

    def _run(self, pipeline: str, params: dict) -> tuple[dict, Path]:
        asset = self.library.create("Sound", "audio")["id"]
        version = self.library.new_version(asset, pipeline, params)["version"]
        for _ in range(4):          # two gates: listen, then package
            record = run(self.library, asset, version, pipelines.get(pipeline), default_registry(),
                         log=lambda _: None)
            if record["status"] != "awaiting-approval":
                break
            from hephaestus.approvals import pending_approvals, set_approval
            for gate in pending_approvals(record):
                set_approval(record, gate["stage_id"], gate["when"], "approved")
            self.library.save_version(record)
        return record, self.library.version_dir(asset, version)

    def test_sound_effects_are_made_levelled_and_packaged(self):
        record, folder = self._run("sfx", {"preset": "laser", "variations": 2, "seed": 1})
        self.assertEqual((record["status"], record["level"]), ("completed", "exported"), record.get("error"))
        names = {a["path"].rsplit("/", 1)[1] for a in record["artifacts"].values() if a["stage"] == "package"}
        self.assertLessEqual({"sound_01.wav", "sound_01.ogg", "sound_02.wav", "sound_02.ogg", "LICENSES.md"}, names)
        for n in (1, 2):
            report = read_json(folder / record["artifacts"][f"process-{n}:report"]["path"])
            self.assertLessEqual(report["true_peak_dbtp"], -1.0)

    def test_imported_music_is_looped_on_bars_and_set_to_loudness(self):
        source = self.tmp / "song.wav"
        sound.write(source, tone(12))
        record, folder = self._run("music", {"source": "import", "audio": str(source), "bpm": 120})
        self.assertEqual(record["status"], "completed", record.get("error"))
        report = read_json(folder / record["artifacts"]["process:report"]["path"])
        self.assertEqual((report["loop"]["bars"], report["duration_s"]), (5, 10.0))
        self.assertTrue(report["loop"]["seam"]["clean"], report["loop"]["seam"])
        self.assertAlmostEqual(report["loudness"]["integrated_lufs"], -24.0, delta=1.0)


if __name__ == "__main__":
    unittest.main()
