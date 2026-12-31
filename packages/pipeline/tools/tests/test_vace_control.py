"""What the video model is told to keep and to draw, without the model."""

import io
import tempfile
import unittest
from pathlib import Path

from tools.core.imageops import lists
from tools.core.providers.contract import StageContext
from tools.core.providers.video import WanVideo

try:
    from PIL import Image
except ImportError:
    Image = None


@unittest.skipUnless(Image, "Pillow not installed")
class ControlTest(unittest.TestCase):
    def test_key_pictures_are_kept_and_the_rest_drawn(self):
        work = Path(tempfile.mkdtemp())
        keys = []
        for colour in ("red", "blue"):
            data = io.BytesIO()
            Image.new("RGB", (32, 32), colour).save(data, "PNG")
            keys.append(data.getvalue())
        made = lists._write(keys, work / "keys")["list"]
        asked = {"width": 64, "height": 64, "frames": 9}
        ctx = StageContext("s", "video.between", work, {"list": made}, {}, print, lambda: False)
        self.assertIsNone(WanVideo()._control(ctx, asked))
        masks = sorted(Path(asked["mask"]).glob("*.png"))
        self.assertEqual([Image.open(m).getpixel((0, 0)) for m in masks], [0, 255, 255, 255, 255, 255, 255, 255, 0])
        last = Image.open(Path(asked["control"]) / "00009.png").getpixel((0, 0))
        self.assertEqual(last, (0, 0, 255))
