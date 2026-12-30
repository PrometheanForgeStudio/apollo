"""ControlNet for Stable Diffusion 1.x, in diffusers' weight format."""

from __future__ import annotations

import numpy
import torch
from diffusers import ControlNetModel
from PIL import Image
from safetensors.torch import load_file

import apollo

from .device import pick


class ControlNetLoader(apollo.Node):
    def run(self, control_net_name: str, file: str, identity: str):
        device, dtype = pick()
        model = ControlNetModel(cross_attention_dim=768)  # the other settings are Stable Diffusion 1.x's
        try:
            model.load_state_dict(load_file(file))
        except RuntimeError as e:
            raise ValueError(f"{control_net_name} is not a Stable Diffusion 1.x ControlNet in diffusers' "
                             f"format: {str(e)[:200]}") from None
        model = model.to(device, dtype).eval()
        if device == "mps":
            model.set_attention_slice("auto")
        return (model,)


class ControlNetApplyAdvanced(apollo.Node):
    def run(self, positive: dict, negative: dict, control_net, image, strength: float,
            start_percent: float, end_percent: float):
        if not strength:
            return positive, negative
        with Image.open(image) as opened:
            pixels = numpy.array(opened.convert("RGB"))
        hint = {"model": control_net, "image": torch.from_numpy(pixels).permute(2, 0, 1)[None].float() / 255,
                "strength": strength, "start": start_percent, "end": end_percent}

        def guided_by_it(conditioning: dict) -> dict:
            return {"parts": [{**p, "control": [*p.get("control", []), hint]} for p in conditioning["parts"]]}

        return guided_by_it(positive), guided_by_it(negative)


def residuals(part: dict, value, t, embeds, region: tuple, full: tuple) -> dict:
    """What a part's ControlNets add to the U-Net for the piece `region` (top, left) of a latent of
    `full` (height, width), as arguments of the U-Net."""
    progress = 1 - float(t) / 999  # 0 at pure noise, 1 at the finished picture
    down = middle = None
    for hint in part.get("control", ()):
        if not hint["start"] <= progress <= hint["end"]:
            continue
        model = hint["model"]
        image = torch.nn.functional.interpolate(hint["image"], size=(full[0] * 8, full[1] * 8), mode="bilinear")
        top, left = region[0] * 8, region[1] * 8
        image = image[..., top:top + value.shape[2] * 8, left:left + value.shape[3] * 8]
        made_down, made_middle = model(value.to(model.dtype), t, encoder_hidden_states=embeds,
                                       controlnet_cond=image.to(model.device, model.dtype),
                                       conditioning_scale=hint["strength"], return_dict=False)
        down = made_down if down is None else [a + b for a, b in zip(down, made_down)]
        middle = made_middle if middle is None else middle + made_middle
    return {} if down is None else {"down_block_additional_residuals": down, "mid_block_additional_residual": middle}
