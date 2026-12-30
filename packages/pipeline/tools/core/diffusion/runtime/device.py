"""Where the models run."""

from __future__ import annotations

import torch


def pick() -> tuple[str, "torch.dtype"]:
    """The device, and the number type the U-Net runs in on it."""
    if torch.cuda.is_available():
        return "cuda", torch.float16
    if torch.backends.mps.is_available():
        return "mps", torch.float16
    return "cpu", torch.float32
