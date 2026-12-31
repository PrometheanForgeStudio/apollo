"""Redraw a picture as pixel art: FLUX.2 klein (MFLUX) with the XPixel LoRA, on Apple Silicon.

The model paints every art pixel as an 8 x 8 block on an even grid, so the sprite stage can read the
real pixels straight back. The LoRA is downloaded from the Models & tools > Downloads page only.
"""
from __future__ import annotations

import json
from pathlib import Path

from tools.core import procs
from tools.core.licensing import LicenceRecord
from tools.core.progress import diffusion_step
from tools.core.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput
from tools.lib.ai_defaults import default_ai_env, hf_hub_cache, mflux_bin, mlx_venv_python

SCRIPT = Path(__file__).resolve().parents[1] / "ai_scripts" / "pixelize_prepare.py"
REPO, REVISION = "rhinoc/xpixel-flux2", "aa051a632a721bef73031634c2423ac435764324"
LORA = "flux2_pixel_lora_v8_5_1.safetensors"
STRENGTH = 1.15         # the model card's recommendation
PROMPT = ("Convert this exact image into authentic hand-drawn {canvas}px pixel art (8x integer pixel blocks, "
          "no grid lines). Strictly preserve the exact original colors, brightness, contrast, lighting, and "
          "background. Use clean natural pixel shading with thin single-pixel edge definition, flat solid pixel "
          "color clusters without dithering, clean limited pixel palette, sharp crisp pixel edges, zero blur, "
          "zero anti-aliasing.")


def lora_path() -> Path:
    return hf_hub_cache() / ("models--" + REPO.replace("/", "--")) / "snapshots" / REVISION / LORA


class Pixelize(Provider):
    order = 650
    id = "mflux-pixelize"
    progress = staticmethod(diffusion_step)
    name = "Pixel-art redraw (FLUX.2 klein + XPixel)"
    kind = "python-worker"
    homepage = f"https://huggingface.co/{REPO}"
    generative_ai = True
    capabilities = [Capability("image.pixelize", "Redraw a picture as pixel art on an 8 px grid",
                               inputs={"image": "image.png"}, outputs={"image": "image.png"})]
    requirements = Requirements(os=("macos",), accelerators=("cpu",), min_memory_gb=16, recommended_memory_gb=24,
                                disk_gb=1, evidence="measured: 90-140 s for 512x512 on a 16 GB Mac")
    install_hint = "Install XPixel from Models & tools > Downloads"
    licences = [
        LicenceRecord("FLUX.2-klein-4B weights", "commercial-clear", weights_licence="Apache-2.0",
                      source_url="https://huggingface.co/black-forest-labs/FLUX.2-klein-4B", verified_on="2026-12-18"),
        LicenceRecord("XPixel LoRA weights", "conditional", weights_licence="CC-BY-SA-4.0",
                      source_url=f"https://huggingface.co/{REPO}", verified_on="2026-12-25",
                      conditions=["Credit rhinoc/xpixel-flux2 (CC-BY-SA-4.0); adapted weights must be shared alike"],
                      notes="The model card does not say what it was trained on, or how the licence treats pictures"),
    ]

    def detect(self) -> ProviderStatus:
        missing = []
        if not Path(mflux_bin("mflux-generate-flux2-edit")).exists():
            missing.append("mflux in the AI environment")
        if not lora_path().is_file():
            missing.append("XPixel weights")
        return ProviderStatus(not missing, REVISION[:7], str(lora_path()), missing,
                              message="" if missing else "pixel-art redraw ready")

    def run(self, ctx: StageContext) -> StageOutput:
        canvas, seed = int(ctx.params["canvas"]), int(ctx.params.get("seed") or 1)
        procs.run([mlx_venv_python(), SCRIPT, ctx.inputs["image"], "--canvas", str(canvas), "--out", ctx.work_dir],
                  ctx.log, cwd=ctx.work_dir, timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        width, height = json.loads((ctx.work_dir / "size.json").read_text(encoding="utf-8"))
        out = ctx.work_dir / "pixelart.png"
        procs.run([mflux_bin("mflux-generate-flux2-edit"), "--image-paths", ctx.work_dir / "input.png",
                   "--lora", lora_path(), str(STRENGTH), "--prompt", PROMPT.format(canvas=canvas),
                   "--seed", str(seed), "--width", str(width), "--height", str(height), "--steps", "4",
                   "--output", out], ctx.log, cwd=ctx.work_dir, env=default_ai_env(),
                  timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        if not out.exists():
            raise RuntimeError("MFLUX finished but wrote no image; see the log")
        return StageOutput({"image": out}, kinds={"image": "image.png"}, model="FLUX.2-klein-4B + XPixel",
                           seed=seed, metadata={"size": [width, height]})


__all__ = ["Pixelize", "REPO", "REVISION", "LORA"]


PROVIDERS = (Pixelize,)
