"""Between pictures and latents."""

from __future__ import annotations

import numpy
import torch
from PIL import Image

import apollo


class VAEDecode(apollo.Node):
    def run(self, samples: dict, vae):
        with torch.inference_mode():
            latent = samples["samples"].to(vae.device, vae.dtype) / vae.config.scaling_factor
            made = vae.decode(latent).sample
        pixels = ((made[0].float().cpu() / 2 + 0.5).clamp(0, 1) * 255).round().to(torch.uint8)
        path = self.work_dir / "image.png"
        Image.fromarray(pixels.permute(1, 2, 0).numpy(), "RGB").save(path)
        return (path,)


def picture_of(path) -> "torch.Tensor":
    """A picture file as [1, 3, height, width] in -1..1, cut to multiples of 8 about its middle."""
    with Image.open(path) as opened:
        picture = opened.convert("RGB")
    width, height = picture.width // 8 * 8, picture.height // 8 * 8
    if not width or not height:
        raise ValueError("a picture to encode is at least 8x8")
    left, top = (picture.width - width) // 2, (picture.height - height) // 2
    picture = picture.crop((left, top, left + width, top + height))
    return torch.from_numpy(numpy.array(picture)).permute(2, 0, 1)[None].float() / 127.5 - 1


def encode(vae, values) -> "torch.Tensor":
    with torch.inference_mode():
        latent = vae.encode(values.to(vae.device, vae.dtype)).latent_dist.mode()
    return (latent * vae.config.scaling_factor).float().cpu()


class VAEEncode(apollo.Node):
    def run(self, pixels, vae):
        return ({"samples": encode(vae, picture_of(pixels))},)
