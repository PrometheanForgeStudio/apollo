"""Upscaling a picture with a Real-ESRGAN x4 model."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy
from PIL import Image

import apollo


def _network():
    """Apollo's Real-ESRGAN code, which the hero route uses too, loaded from its file."""
    path = Path(__file__).resolve().parents[2] / "models" / "realesrgan" / "upscale.py"
    spec = importlib.util.spec_from_file_location("apollo_realesrgan", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class UpscaleModelLoader(apollo.Node):
    def run(self, model_name: str, file: str, identity: str):
        esrgan = _network()
        try:
            return ((esrgan, esrgan.load(Path(file))),)
        except (RuntimeError, KeyError, AttributeError) as e:
            raise ValueError(f"{model_name} is not a Real-ESRGAN x4plus model: {str(e)[:200]}") from None


class ImageUpscaleWithModel(apollo.Node):
    def run(self, upscale_model, image):
        esrgan, model = upscale_model
        with Image.open(image) as opened:
            picture = opened.convert("RGBA" if "A" in opened.getbands() else "RGB")
        colours = esrgan.upscale(model, numpy.array(picture.convert("RGB"), dtype=numpy.float32) / 255)
        made = Image.fromarray((colours * 255).round().astype(numpy.uint8), "RGB")
        if picture.mode == "RGBA":
            made.putalpha(picture.getchannel("A").resize(made.size, Image.LANCZOS))
        path = self.work_dir / "image.png"
        made.save(path)
        return (path,)
