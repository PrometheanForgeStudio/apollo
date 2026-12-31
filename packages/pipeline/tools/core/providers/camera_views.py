"""Draw one object from four camera angles: FLUX.2 klein (MFLUX) with fal's sprite-sheet LoRA.

The sheet is 2 x 2: three-quarter from the front right, three-quarter from the front left, side and
top. The LoRA is downloaded from the Models & tools > Downloads page only.
"""
from __future__ import annotations

from pathlib import Path

from tools.core import procs
from tools.core.licensing import LicenceRecord
from tools.core.progress import diffusion_step
from tools.core.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput
from tools.lib.ai_defaults import default_ai_env, hf_hub_cache, mflux_bin

REPO, REVISION = "fal/flux-2-klein-4b-spritesheet-lora", "6d3128f9223f585251ad3a02dd0d8082c9b5ca3f"
LORA = "flux-spritesheet-lora.safetensors"
STRENGTH = 1.1              # the model card's recommendation
PROMPT = "2x2 sprite sheet"  # the model card's trigger
SIDE = 1024


def lora_path() -> Path:
    return hf_hub_cache() / ("models--" + REPO.replace("/", "--")) / "snapshots" / REVISION / LORA


class CameraViews(Provider):
    order = 360
    id = "mflux-camera-views"
    progress = staticmethod(diffusion_step)
    name = "Camera angles (FLUX.2 klein + sprite-sheet LoRA)"
    kind = "python-worker"
    homepage = f"https://huggingface.co/{REPO}"
    generative_ai = True
    capabilities = [Capability("image.camera-views", "Draw an object from four camera angles",
                               inputs={"image": "image.png"}, outputs={"image": "image.png"})]
    requirements = Requirements(os=("macos",), accelerators=("cpu",), min_memory_gb=16, recommended_memory_gb=24,
                                disk_gb=1, evidence="run on an Apple M1 Pro with 16 GB")
    install_hint = "Install Camera angles from Models & tools > Downloads"
    licences = [
        LicenceRecord("FLUX.2-klein-4B weights", "commercial-clear", weights_licence="Apache-2.0",
                      source_url="https://huggingface.co/black-forest-labs/FLUX.2-klein-4B", verified_on="2026-12-18"),
        LicenceRecord("Sprite-sheet LoRA weights", "commercial-clear", weights_licence="Apache-2.0",
                      source_url=f"https://huggingface.co/{REPO}", verified_on="2026-12-30",
                      notes="The model card does not say what it was trained on"),
    ]

    def detect(self) -> ProviderStatus:
        missing = []
        if not Path(mflux_bin("mflux-generate-flux2-edit")).exists():
            missing.append("mflux in the AI environment")
        if not lora_path().is_file():
            missing.append("camera-angle weights")
        return ProviderStatus(not missing, REVISION[:7], str(lora_path()), missing,
                              message="" if missing else "camera angles ready")

    def run(self, ctx: StageContext) -> StageOutput:
        seed = int(ctx.params.get("seed") or 1)
        out = ctx.work_dir.resolve() / "views.png"
        procs.run([mflux_bin("mflux-generate-flux2-edit"), "--image-paths", ctx.inputs["image"].resolve(),
                   "--lora", lora_path(), str(STRENGTH), "--prompt", PROMPT, "--seed", str(seed),
                   "--width", str(SIDE), "--height", str(SIDE), "--steps", "4", "--output", out],
                  ctx.log, cwd=ctx.work_dir, env=default_ai_env(), timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        if not out.exists():
            raise RuntimeError("MFLUX finished but wrote no image; see the log")
        return StageOutput({"image": out}, kinds={"image": "image.png"}, model="FLUX.2-klein-4B + sprite sheet",
                           seed=seed)


__all__ = ["CameraViews", "REPO", "REVISION", "LORA"]


PROVIDERS = (CameraViews,)
