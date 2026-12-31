"""LoRAs in the common (kohya) format for Stable Diffusion 1.x.

A loader only notes the LoRA on the model. Its weights are added for as long as the model is used,
then taken out again, so that the same model without it stays as it was.
"""

from __future__ import annotations

import contextlib

import torch
from safetensors.torch import load_file

import apollo

UNET, TEXT = "lora_unet_", "lora_te_"


def _modules(target, prefix: str) -> dict:
    """The LoRA key of every module that can carry one."""
    found = {}
    for name, module in target.named_modules():
        if not isinstance(module, (torch.nn.Linear, torch.nn.Conv2d)):
            continue
        key = name.replace(".", "_")
        found[prefix + key] = module
        if prefix == TEXT and not name.startswith("text_model."):  # transformers 5 dropped that level
            found[f"{prefix}text_model_{key}"] = module
    return found


def _named(weights: dict, prefix: str) -> set[str]:
    return {key.split(".")[0] for key in weights if key.startswith(prefix) and key.endswith(".lora_down.weight")}


def read(path: str, unet, encoder=None) -> dict:
    """The LoRA's weights, after checking that they are for this model."""
    weights = load_file(path)
    for target, prefix, what in ((unet, UNET, "model"), (encoder, TEXT, "text encoder")):
        if target is not None and (stray := _named(weights, prefix) - set(_modules(target, prefix))):
            raise ValueError(f"this LoRA is not for this {what}: it has no {sorted(stray)[0]}")
    if not _named(weights, UNET) and not _named(weights, TEXT):
        raise ValueError("this file holds no Stable Diffusion LoRA weights in the kohya format")
    return weights


@contextlib.contextmanager
def applied(target, prefix: str, loras: list):
    """`target` with each (weights, strength) added, and as it was afterwards."""
    before: dict = {}
    try:
        if loras:
            modules = _modules(target, prefix)
        for weights, strength in loras:
            for key in _named(weights, prefix) if strength else ():
                module = modules[key]
                down = weights[f"{key}.lora_down.weight"].float()
                up = weights[f"{key}.lora_up.weight"].float()
                alpha = float(weights.get(f"{key}.alpha", down.shape[0]))
                weight = module.weight.data
                change = (up.flatten(1).to(weight.device) @ down.flatten(1).to(weight.device)).reshape(weight.shape)
                before.setdefault(module, weight.clone())
                weight += (change * (strength * alpha / down.shape[0])).to(weight.dtype)
        yield target
    finally:
        for module, weight in before.items():
            module.weight.data.copy_(weight)


def _with(part: dict, weights: dict, strength: float) -> dict:
    return {**part, "loras": [*part.get("loras", []), (weights, strength)]}


class LoraLoader(apollo.Node):
    def run(self, model: dict, clip: dict, lora_name: str, strength_model: float, strength_clip: float,
            file: str, identity: str):
        weights = read(file, model["unet"], clip["encoder"])
        return _with(model, weights, strength_model), _with(clip, weights, strength_clip)


class LoraLoaderModelOnly(apollo.Node):
    def run(self, model: dict, lora_name: str, strength_model: float, file: str, identity: str):
        return (_with(model, read(file, model["unet"]), strength_model),)
