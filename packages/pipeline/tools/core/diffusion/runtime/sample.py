"""The denoising loop, over diffusers' schedulers."""

from __future__ import annotations

import inspect

import torch
from diffusers import (DDIMScheduler, DPMSolverMultistepScheduler, EulerAncestralDiscreteScheduler,
                       EulerDiscreteScheduler, HeunDiscreteScheduler, UniPCMultistepScheduler)

import apollo

SAMPLERS = {"euler": EulerDiscreteScheduler, "euler_ancestral": EulerAncestralDiscreteScheduler,
            "heun": HeunDiscreteScheduler, "dpmpp_2m": DPMSolverMultistepScheduler,
            "ddim": DDIMScheduler, "uni_pc": UniPCMultistepScheduler}
SPACINGS = {"karras": "use_karras_sigmas", "exponential": "use_exponential_sigmas"}


def scheduler_for(config: dict, sampler: str, schedule: str):
    cls = SAMPLERS[sampler]
    wanted = {"timestep_spacing": "linspace"}
    if sampler == "ddim":
        wanted["clip_sample"] = False
    if schedule != "normal":
        if SPACINGS[schedule] not in inspect.signature(cls.__init__).parameters:
            raise ValueError(f"the {sampler} sampler has no {schedule} scheduler; choose normal")
        wanted[SPACINGS[schedule]] = True
    return cls.from_config(config, **wanted)


class KSampler(apollo.Node):
    def run(self, model: dict, positive: dict, negative: dict, latent_image: dict, seed: int, steps: int,
            cfg: float, sampler_name: str, scheduler: str, denoise: float):
        if denoise <= 0:
            return (latent_image,)
        unet = model["unet"]
        device, dtype = unet.device, unet.dtype
        schedule = scheduler_for(model["scheduler"], sampler_name, scheduler)
        # Less than full denoising is the end of a longer schedule, so `steps` steps are still run.
        total = steps if denoise >= 1 else int(steps / denoise)
        schedule.set_timesteps(total, device=device)
        start = (total - steps) * schedule.order
        timesteps = schedule.timesteps[start:]
        if hasattr(schedule, "set_begin_index"):
            schedule.set_begin_index(start)
        latent = latent_image["samples"]
        # Noise is made on the CPU, so that a seed means the same on every device.
        generator = torch.Generator("cpu").manual_seed(seed)
        noise = torch.randn(latent.shape, generator=generator)
        sample = schedule.add_noise(latent.to(device), noise.to(device), timesteps[:1])
        extra = {"generator": generator} if "generator" in inspect.signature(schedule.step).parameters else {}

        def predict(value, t, conditioning):
            embeds = conditioning["embeds"].to(device, dtype)
            return unet(value.to(dtype), t, encoder_hidden_states=embeds).sample.float()

        with torch.inference_mode():
            for number, t in enumerate(timesteps, 1):
                value = schedule.scale_model_input(sample, t)
                out = predict(value, t, positive)
                if cfg != 1.0:
                    other = predict(value, t, negative)
                    out = other + cfg * (out - other)
                sample = schedule.step(out, t, sample, **extra).prev_sample
                print(f"{number * 100 // len(timesteps)}%| {number}/{len(timesteps)}", flush=True)
        if not torch.isfinite(sample).all():
            raise RuntimeError("sampling gave numbers that are not finite")
        return ({"samples": sample.float().cpu()},)
