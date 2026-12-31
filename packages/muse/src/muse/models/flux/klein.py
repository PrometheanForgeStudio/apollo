"""One way to ask for a picture: FLUX.2 Klein on whichever engine this machine has, or Qwen-Image.

MFLUX on Apple Silicon; stable-diffusion.cpp elsewhere (and on a Mac without MFLUX).
APOLLO_PICTURE_ENGINE=mflux|sdcpp forces one. Qwen-Image runs on stable-diffusion.cpp only.
"""

from __future__ import annotations

import os
from pathlib import Path

from muse import glb
from muse.models.flux import install as sdcpp_setup
from muse.lib.ai_defaults import default_ai_env, mflux_bin

_MFLUX = {False: "mflux-generate-flux2", True: "mflux-generate-flux2-edit"}


def engine(edit: bool = False, model: str = "flux") -> str | None:
    """"mflux" or "sdcpp", whichever can draw now; None when neither can."""
    if model == "qwen":
        return "sdcpp" if sdcpp_setup.installed("qwen") else None
    forced = os.environ.get("APOLLO_PICTURE_ENGINE")
    ready = {"mflux": Path(mflux_bin(_MFLUX[True]) if edit else mflux_bin()).exists(),
             "sdcpp": sdcpp_setup.installed()}
    return next((name for name in ([forced] if forced else ["mflux", "sdcpp"]) if ready.get(name)), None)


def _size(reference: Path, step: int = 16) -> tuple[int, int]:
    """The reference's own size, in the multiples the model takes (FLUX 16, Qwen 32), no side over 1024."""
    with open(reference, "rb") as f:
        width, height = glb.image_size(f.read(1 << 16))
    if not width or not height:
        return 1024, 1024
    scale = min(1.0, 1024 / max(width, height))
    return tuple(max(256, round(v * scale / step) * step) for v in (width, height))


def _references(reference: Path | list[Path]) -> list[Path]:
    return reference if isinstance(reference, list) else [reference]


def command(prompt: str, seed: int, steps: int, out: Path, reference: Path | None = None,
            width: int | None = None, height: int | None = None, model: str = "flux") -> tuple[list, dict]:
    """(argv, environment) that draws `out` from words, or from `reference` changed as the words say."""
    env = default_ai_env()
    chosen = engine(edit=reference is not None, model=model)
    if chosen is None and model == "qwen":
        raise RuntimeError("Qwen-Image is not installed: install it from Models & tools")
    if chosen is None:
        raise RuntimeError("no picture engine: install MFLUX (Apple Silicon) or FLUX.2 Klein for "
                           "stable-diffusion.cpp from Models & tools")
    if chosen == "mflux":
        argv = [mflux_bin(_MFLUX[reference is not None])]
        if reference is not None:
            argv += ["--image-paths", *_references(reference)]
            env["HF_HUB_OFFLINE"] = "1"        # never a download from here
        argv += ["--prompt", prompt, "--seed", str(seed), "--steps", str(steps)]
        if width and height:
            argv += ["--width", str(width), "--height", str(height)]
        return [*argv, "--output", out], env
    files = sdcpp_setup.weights(model)
    step = 32 if model == "qwen" else 16
    if reference is not None and not (width and height):
        width, height = _size(_references(reference)[0], step)
    width, height = (max(256, round((v or 1024) / step) * step) for v in (width, height))
    binary = sdcpp_setup.binary()
    # A prebuilt HIP build looks for ROCm's libraries, which are not on the loader path by themselves.
    if Path("/opt/rocm/lib").is_dir():
        env["LD_LIBRARY_PATH"] = os.pathsep.join(filter(None, ["/opt/rocm/lib", env.get("LD_LIBRARY_PATH")]))
    argv = [binary, "--diffusion-model", files["diffusion_model"], "--vae", files["vae"], "--llm", files["llm"],
            "-p", prompt, "--cfg-scale", "1.0", "--sampling-method", "euler", "--steps", str(steps),
            "-W", str(width), "-H", str(height), "--seed", str(seed), "--diffusion-fa",
            "-o", out]
    if reference is not None:
        for one in _references(reference):
            argv += ["-r", one]
        if "llm_vision" in files:
            argv += ["--llm_vision", files["llm_vision"]]
    return argv, env
