"""What the U-Net predicts for a positive and a negative conditioning."""

from __future__ import annotations

import torch

from .control import residuals


def _one(unet, value, t, part: dict, region: tuple, full: tuple):
    """The prediction for `value`, the piece at `region` (top, left) of a latent of `full` size."""
    embeds = part["embeds"].to(unet.device, unet.dtype)
    added = residuals(part, value, t, embeds, region, full)
    return unet(value.to(unet.dtype), t, encoder_hidden_states=embeds, **added).sample.float()


def _negative(unet, value, t, negative: dict, region: tuple, full: tuple):
    """The negative over this piece of the picture, its parts averaged by strength."""
    parts = negative["parts"]
    if any("area" in part for part in parts):
        raise ValueError("an area on the negative conditioning is not supported")
    strengths = [part.get("strength", 1.0) for part in parts]
    made = sum(_one(unet, value, t, part, region, full) * s for part, s in zip(parts, strengths))
    return made / sum(strengths)


def guided(unet, value, t, positive: dict, negative: dict, cfg: float):
    """Classifier-free guidance, area by area.

    Each positive part is set against the negative over the same piece of the picture: two
    predictions made on different pieces differ for that alone, and guidance would magnify it.
    Where areas overlap they are averaged by strength; where none reaches, the negative stands."""
    parts = positive["parts"]
    size = (value.shape[2], value.shape[3])
    full = (*size, 0, 0)
    seen: dict = {}

    def other(area):
        if area not in seen:
            high, wide, top, left = area
            piece = value[..., top:top + high, left:left + wide]
            seen[area] = _negative(unet, piece, t, negative, (top, left), size)
        return seen[area]

    def part_of(part, area, piece):
        made = _one(unet, piece, t, part, area[2:], size)
        return made if cfg == 1.0 else other(area) + cfg * (made - other(area))

    if len(parts) == 1 and "area" not in parts[0]:
        return part_of(parts[0], full, value)
    total, weight = torch.zeros_like(value), torch.zeros_like(value)
    for part in parts:
        high, wide, top, left = part.get("area") or full
        where = (..., slice(top, top + high), slice(left, left + wide))
        piece = value[where]
        if not piece.numel():
            raise ValueError("a conditioning's area is outside the picture")
        strength = part.get("strength", 1.0)
        total[where] += part_of(part, (high, wide, top, left), piece) * strength
        weight[where] += strength
    covered = weight > 0
    made = total / torch.where(covered, weight, torch.ones_like(weight))
    return made if covered.all() else torch.where(covered, made, other(full))
