"""An empty latent picture to sample into."""

from __future__ import annotations

import torch

import apollo


class EmptyLatentImage(apollo.Node):
    def run(self, width: int, height: int):
        if width % 8 or height % 8:
            raise ValueError(f"width and height are multiples of 8, not {width}x{height}")
        return ({"samples": torch.zeros(1, 4, height // 8, width // 8)},)
