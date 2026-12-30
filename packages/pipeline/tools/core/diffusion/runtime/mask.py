"""Masks: white is what gets drawn."""

from __future__ import annotations

import numpy
import torch
from PIL import Image

import apollo

from .vae import encode, picture_of


def read(path, size: tuple[int, int]) -> "torch.Tensor":
    """A mask file as [1, 1, height, width] in 0..1, at this (width, height)."""
    with Image.open(path) as opened:
        grey = opened.convert("L").resize(size, Image.BILINEAR)
    return torch.from_numpy(numpy.array(grey)).float()[None, None] / 255


def latent_mask(latent: dict, device):
    """The latent's noise mask at the latent's size, or None."""
    mask = latent.get("noise_mask")
    if mask is None:
        return None
    return torch.nn.functional.interpolate(mask, size=latent["samples"].shape[-2:], mode="bilinear").to(device)


class SetLatentNoiseMask(apollo.Node):
    def run(self, samples: dict, mask):
        high, wide = samples["samples"].shape[-2:]
        return ({**samples, "noise_mask": read(mask, (wide * 8, high * 8))},)


class VAEEncodeForInpaint(apollo.Node):
    def run(self, pixels, vae, mask, grow_mask_by: int):
        values = picture_of(pixels)
        high, wide = values.shape[-2:]
        hole = read(mask, (wide, high))
        # What is to be drawn is greyed before encoding, so that it does not leak into the result.
        values = values * (hole < 0.5)
        grown = hole
        if grow_mask_by:  # a few pixels more, so that the seam is drawn too
            grown = torch.nn.functional.max_pool2d(hole, 2 * grow_mask_by + 1, stride=1, padding=grow_mask_by)
        return ({"samples": encode(vae, values), "noise_mask": grown},)
