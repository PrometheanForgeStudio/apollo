"""D3 audio + D4 2D provider real runs. Skipped when the tool is absent; nothing is downloaded.

- D4: `2d` (Pillow) packs a sprite frame into an atlas and runs 2D quality checks.
- D3: `ffmpeg-audio` (ffmpeg/ffprobe) measures loudness/true peak and writes a processed copy.
"""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

FFMPEG = None
try:
    from shutil import which

    FFMPEG = which("ffmpeg")
    FFPROBE = which("ffprobe")
except Exception:  # pragma: no cover
    FFMPEG = FFPROBE = None

FFMPEG_OK = bool(FFMPEG and FFPROBE)


def _make_wav(tmp: Path) -> Path:
    wav = tmp / "tone.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
         "-ar", "48000", str(wav)],
        capture_output=True, check=True,
    )
    return wav


@unittest.skipUnless(FFMPEG_OK, "ffmpeg/ffprobe not on PATH")
class FfmpegAudioTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.work = self.tmp / "work"; self.work.mkdir()
        self.log = self.tmp / "stage.log"

    def _ctx(self, capability: str, inputs: dict, params: dict | None = None):
        from tools.core.providers import StageContext
        return StageContext("s1", capability, self.work, inputs, params or {},
                            self.log, lambda: False, timeout_s=120)

    def test_detect_reports_installed(self):
        from tools.core.providers.ffmpeg_audio import FfmpegAudio
        st = FfmpegAudio().detect()
        self.assertTrue(st.installed, st.missing)

    def test_process_measures_loudness_and_true_peak(self):
        from tools.core.providers.ffmpeg_audio import FfmpegAudio
        wav = _make_wav(self.tmp)
        ctx = self._ctx("audio.process", {"audio": wav})
        out = FfmpegAudio().run(ctx)
        rep = json.loads(out.artifacts["report"].read_text())
        self.assertTrue(out.artifacts["audio"].exists())
        self.assertEqual(out.kinds["audio"], "audio.wav")
        self.assertEqual(out.kinds["report"], "report.json")
        loud = rep["loudness"]
        self.assertIn("integrated_lufs", loud)
        self.assertIn("true_peak_dbtp", loud)
        self.assertTrue(rep["passed"])


try:  # Pillow optional; this suite is skipped without it
    from PIL import Image as _PIL_IMAGE  # noqa: F401
    PIL_OK = True
except Exception:
    PIL_OK = False


@unittest.skipUnless(PIL_OK, "Pillow not installed")
class TwoDTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.work = self.tmp / "work"; self.work.mkdir()
        self.log = self.tmp / "stage.log"

    def _ctx(self, capability: str, inputs: dict, params: dict | None = None):
        from tools.core.providers import StageContext
        return StageContext("s1", capability, self.work, inputs, params or {},
                            self.log, lambda: False, timeout_s=120)

    def test_detect_reports_installed(self):
        from tools.core.providers.twod import TwoD
        st = TwoD().detect()
        self.assertTrue(st.installed, st.missing)
        self.assertIsNotNone(st.version)

    def test_pack_atlas_writes_atlas_and_manifest(self):
        from PIL import Image
        from tools.core.providers.twod import TwoD
        frame = self.tmp / "frame.png"
        Image.new("RGBA", (64, 64), (200, 100, 50, 255)).save(frame)
        ctx = self._ctx("image.pack.atlas", {"frames": frame})
        out = TwoD().run(ctx)
        atlas, manifest = out.artifacts["atlas"], out.artifacts["manifest"]
        self.assertTrue(atlas.exists())
        self.assertTrue(manifest.exists())
        man = json.loads(manifest.read_text())
        self.assertEqual(man["size"], [64, 64])  # block multiple of 4
        self.assertEqual(len(man["frames"]), 1)
        self.assertEqual(out.kinds["atlas"], "image.png")
        self.assertEqual(out.kinds["manifest"], "report.json")

    def test_check_2d_passes_block_multiple_and_fails_odd(self):
        from PIL import Image
        from tools.core.providers.twod import TwoD
        good = self.tmp / "good.png"
        Image.new("RGBA", (64, 64), (1, 2, 3, 255)).save(good)
        ok = TwoD().run(self._ctx("image.check.2d", {"image": good}))
        rep = json.loads(ok.artifacts["report"].read_text())
        self.assertTrue(rep["passed"], rep["checks"])
        block = [c for c in rep["checks"] if c["id"] == "image.block-size"][0]
        self.assertEqual(block["status"], "pass")

        odd = self.tmp / "odd.png"
        Image.new("RGBA", (10, 10), (1, 2, 3, 255)).save(odd)
        bad = TwoD().run(self._ctx("image.check.2d", {"image": odd}))
        rep = json.loads(bad.artifacts["report"].read_text())
        self.assertFalse(rep["passed"])
        block = [c for c in rep["checks"] if c["id"] == "image.block-size"][0]
        self.assertEqual(block["status"], "fail")
        self.assertEqual(block["measured"], "10x10")


if __name__ == "__main__":
    unittest.main()
