"""The NVIDIA and AMD installers: what they pick and what they patch. No GPU here, so nothing is built."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from hephaestus import gpu
from muse.models.hunyuan import install_linux as hunyuan
from muse.models.sf3d import install as sf3d_setup

ROCMINFO = """  Name:                    AMD Ryzen 9
  Device Type:             CPU
  Name:                    gfx1100
  Uuid:                    GPU-abc123
  Device Type:             GPU
  Name:                    gfx1036
  Uuid:                    GPU-XX
  Device Type:             GPU
"""


class Detection(unittest.TestCase):
    def test_the_card_not_the_integrated_gpu(self):
        self.assertEqual(gpu.gfx_targets(ROCMINFO), ["gfx1100"])

    def test_torch_follows_the_rocm_runtime(self):
        self.assertEqual(gpu.rocm_torch((7, 1))[0], "rocm7.1")
        self.assertEqual(gpu.rocm_torch((6, 2))[1], "2.5.1")
        self.assertIsNone(gpu.rocm_torch((5, 7)))
        self.assertIsNone(gpu.rocm_torch(None))


class HunyuanRoutes(unittest.TestCase):
    def nvidia(self, capability="89", driver=(12, 8), nvcc=(12, 4)):
        return mock.patch.multiple(gpu, linux_vendor=lambda: "nvidia", compute_capability=lambda: capability,
                                   driver_cuda=lambda: driver, nvcc_version=lambda: nvcc)

    def test_nvidia_pairs(self):
        with self.nvidia():
            plan = hunyuan.route()
            self.assertEqual((plan["tag"], plan["torch"]), ("cu124", "2.5.1"))
            self.assertIn(str(hunyuan.LOCK), hunyuan.pip_commands(plan, "uv")[2])
        with self.nvidia("120", nvcc=(12, 8)):
            self.assertEqual(hunyuan.route()["tag"], "cu128")

    def test_what_is_missing_is_said(self):
        for kwargs, words in (({"driver": (12, 0)}, "driver"), ({"nvcc": None}, "nvcc"), ({"nvcc": (11, 8)}, "nvcc")):
            with self.subTest(words), self.nvidia(**kwargs), self.assertRaisesRegex(RuntimeError, words):
                hunyuan.route()
        with mock.patch.object(gpu, "linux_vendor", return_value=None), self.assertRaises(RuntimeError):
            hunyuan.route()

    def test_the_lock_is_there_and_requirements_are_filtered(self):
        self.assertIn("bpy==4.2.0", hunyuan.LOCK.read_text(encoding="utf-8"))
        kept = hunyuan.requirements("--extra-index-url x\nbpy==4.0\ngradio==5.0\nonnxruntime==1.16.3\ntrimesh==4.4.7  # mesh\n")
        self.assertEqual(kept, ["bpy==4.2.0", "onnxruntime>=1.18", "trimesh==4.4.7"])

    def test_the_amd_patches_apply_once_and_refuse_changed_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            texts: dict[str, str] = {}
            for name, anchor, _, _, count in hunyuan.ROCM_PATCHES:
                texts[name] = texts.get(name, "") + (anchor + "\n") * count
            for name, text in texts.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(text, encoding="utf-8")
            hunyuan.patch_checkout(root)
            once = {n: (root / n).read_text(encoding="utf-8") for n in texts}
            hunyuan.patch_checkout(root)
            self.assertEqual({n: (root / n).read_text(encoding="utf-8") for n in texts}, once)
            self.assertNotIn('.to("cuda:0")', once[hunyuan._ATTN])
            (root / hunyuan._ATTN).write_text("changed upstream", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "no longer matches"):
                hunyuan.patch_checkout(root)


class Sf3dRocm(unittest.TestCase):
    def test_the_patches(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, anchor, _, _ in sf3d_setup.ROCM_PATCHES:
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(anchor + "\n", encoding="utf-8")
            sf3d_setup.patch_rocm(root)
            sf3d_setup.patch_rocm(root)
            self.assertIn("torch.version.hip", (root / "texture_baker/setup.py").read_text(encoding="utf-8"))
            self.assertIn("rembg[cpu]", (root / "requirements.txt").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
