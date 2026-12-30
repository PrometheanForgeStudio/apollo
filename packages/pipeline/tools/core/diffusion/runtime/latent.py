"""An empty latent picture to sample into."""

from __future__ import annotations

import torch

import apollo


class EmptyLatentImage(apollo.Node):
    def run(self, width: int, height: int):
        if width % 8 or height % 8:
            raise ValueError(f"width and height are multiples of 8, not {width}x{height}")
        return ({"samples": torch.zeros(1, 4, height // 8, width // 8)},)


def _resize(latent: dict, wide: int, high: int, method: str, crop: str) -> dict:
    samples = latent["samples"]
    if crop == "center":  # cut to the new shape about the middle before scaling
        have_high, have_wide = samples.shape[-2:]
        cut_wide = min(have_wide, round(have_high * wide / high))
        cut_high = min(have_high, round(have_wide * high / wide))
        top, left = (have_high - cut_high) // 2, (have_wide - cut_wide) // 2
        samples = samples[..., top:top + cut_high, left:left + cut_wide]
    smooth = {"align_corners": False} if method in ("bilinear", "bicubic") else {}
    made = torch.nn.functional.interpolate(samples, size=(high, wide), mode=method, **smooth)
    return {**latent, "samples": made}


class LatentUpscale(apollo.Node):
    def run(self, samples: dict, upscale_method: str, width: int, height: int, crop: str):
        have_high, have_wide = samples["samples"].shape[-2:]
        if not width and not height:
            return (samples,)
        # A side given as 0 keeps the picture's shape.
        width = width or round(height * have_wide / have_high)
        height = height or round(width * have_high / have_wide)
        return (_resize(samples, max(width // 8, 1), max(height // 8, 1), upscale_method, crop),)


class LatentUpscaleBy(apollo.Node):
    def run(self, samples: dict, upscale_method: str, scale_by: float):
        high, wide = samples["samples"].shape[-2:]
        return (_resize(samples, max(round(wide * scale_by), 1), max(round(high * scale_by), 1),
                        upscale_method, "disabled"),)
