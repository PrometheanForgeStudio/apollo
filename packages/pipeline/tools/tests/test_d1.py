"""D1 prop-3d-from-brief providers. Real runs against cached weights:

- MFLUX FLUX.2 Klein 4B (Apache-2.0, cached in the HF hub) generates a concept image.
- BiRefNet (MIT, weights cached at ~/.u2net) removes the background to an RGBA cutout.
Both inference paths run in ~/.venv/mlx315/bin/python; skipped when that venv is absent.
"""

import importlib.util
import tempfile
import unittest
from pathlib import Path

MLX_PYTHON = Path.home() / ".venv" / "mlx315" / "bin" / "python"


def _mlx_ok() -> bool:
    return MLX_PYTHON.exists()


@unittest.skipUnless(_mlx_ok(), "mlx venv python not found at ~/.venv/mlx315/bin/python")
class MfluxFlux2Test(unittest.TestCase):
    def test_detect_reports_installed(self):
        from tools.core.providers.mflux import MfluxFlux2
        prov = MfluxFlux2()
        st = prov.detect()
        self.assertTrue(st.installed, st.missing)
        self.assertIsNotNone(st.location)
        self.assertIsNotNone(st.version)

    @unittest.skipUnless(importlib.util.find_spec("PIL"), "Pillow not installed")
    def test_generate_flux2_klein(self):
        from tools.core.providers import StageContext
        from tools.core.providers.mflux import MfluxFlux2
        import tempfile
        tmp = Path(tempfile.mkdtemp())
        work = tmp / "work"; work.mkdir()
        ctx = StageContext("concept", "image.generate", work, {},
                           {"prompt": "a simple wooden crate on a plain gray background",
                            "seed": 1, "width": 512, "height": 512, "steps": 4},
                           tmp / "stage.log", lambda: False, timeout_s=900)
        out = MfluxFlux2().run(ctx)
        img = out.artifacts["image"]
        self.assertTrue(img.exists(), "MFLUX wrote no image")
        self.assertEqual(out.kinds["image"], "image.png")
        self.assertEqual(out.model, "FLUX.2-klein-4B")
        self.assertEqual(out.seed, 1)
        self.assertGreater(img.stat().st_size, 1000)
        from PIL import Image
        with Image.open(img) as im:
            self.assertEqual(im.mode, "RGB")
            self.assertEqual(im.size, (512, 512))


@unittest.skipUnless(_mlx_ok(), "mlx venv python not found at ~/.venv/mlx315/bin/python")
class BirefNetTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.work = self.tmp / "work"; self.work.mkdir()
        self.log = self.tmp / "stage.log"
        from tools.core.providers import StageContext
        self.ctx = StageContext("cutout", "image.remove-background", self.work, {},
                                {}, self.log, lambda: False, timeout_s=600)

    def test_detect_reports_installed(self):
        from tools.core.providers.birefnet import BirefNet
        st = BirefNet().detect()
        self.assertTrue(st.installed, st.missing)

    @unittest.skipUnless(importlib.util.find_spec("PIL"), "Pillow not installed")
    def test_remove_background(self):
        from tools.core.providers.birefnet import BirefNet
        from PIL import Image
        import numpy as np
        # a solid foreground square on a contrasting background (big enough to survive 1024 resize)
        img = Image.new("RGB", (128, 128), (120, 60, 30))  # background
        for y in range(30, 98):
            for x in range(30, 98):
                img.putpixel((x, y), (10, 200, 10))  # foreground square
        inp = self.tmp / "in.png"; img.save(inp)
        ctx = self.ctx
        ctx.inputs = {"image": inp}
        out = BirefNet().run(ctx)
        cut = out.artifacts["image"]
        self.assertTrue(cut.exists(), "BiRefNet wrote no cutout")
        self.assertEqual(out.kinds["image"], "image.png")
        with Image.open(cut) as im:
            self.assertEqual(im.mode, "RGBA")
            self.assertEqual(im.size, (128, 128))
        a = np.asarray(Image.open(cut))[:, :, 3]
        self.assertGreater(a.max(), 128)
        self.assertLess(a.min(), 128)


if __name__ == "__main__":
    unittest.main()
