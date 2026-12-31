"""MFLUX (mflux-community): FLUX.2 Klein text-to-image on Apple Silicon via MLX.

Generates a concept image from a brief. Weights are downloaded once from
black-forest-labs/FLUX.2-klein-4B into the Hugging Face cache on first run.
"""

from __future__ import annotations

from pathlib import Path

from muse.models.flux import klein, install as sdcpp_setup
from hephaestus import procs
from hephaestus.licensing import LicenceRecord
from hephaestus.progress import diffusion_step
from hephaestus.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput
from muse.lib.ai_defaults import mflux_bin


class MfluxFlux2(Provider):
    order = 200
    id = "mflux-flux2"
    progress = staticmethod(diffusion_step)
    name = "FLUX.2 Klein 4B"
    kind = "python-worker"
    homepage = "https://github.com/mflux-community/mflux"
    generative_ai = True
    capabilities = [Capability(
        "image.generate",
        "Concept image from a text brief (FLUX.2 Klein 4B via MFLUX/MLX)",
        inputs={"prompt": "text", "seed": "int", "width": "int", "height": "int"},
        outputs={"image": "image.png"},
    )]
    model, model_name, default_steps, default_size = "flux", "FLUX.2-klein-4B", 4, 512
    requirements = Requirements(
        os=("macos", "linux", "windows"), accelerators=("metal", "cuda", "rocm", "cpu"),
        min_memory_gb=16, recommended_memory_gb=24, disk_gb=6, network=True,
        evidence="MFLUX README; measured here: ~10.5 GB peak MLX memory, ~23 s for 512x512 on M1 Pro 16 GB",
    )
    install_hint = ("Install MFLUX yourself into ~/.venv/mlx315/bin (pip install mflux); it downloads "
                    "FLUX.2-klein-4B weights (~6 GB) from Hugging Face on first run — Apollo never downloads them")
    licences = [
        LicenceRecord("MFLUX", "not-applicable", code_licence="MIT",
                      source_url="https://github.com/mflux-community/mflux", verified_on="2026-12-18"),
        LicenceRecord("stable-diffusion.cpp (where MFLUX is not used)", "not-applicable", code_licence="MIT",
                      source_url="https://github.com/leejet/stable-diffusion.cpp", verified_on="2026-12-26"),
        LicenceRecord("FLUX.2-klein-4B weights", "commercial-clear", weights_licence="Apache-2.0",
                      source_url="https://huggingface.co/black-forest-labs/FLUX.2-klein-4B", verified_on="2026-12-18"),
    ]

    def install(self, log) -> ProviderStatus:
        """MFLUX is installed by the operator into its own MLX venv; Apollo never downloads weights."""
        from pathlib import Path as _P
        _P(log).write_text("MFLUX is not installed by Apollo. Install it yourself: "
                           + self.install_hint + "\n")
        raise RuntimeError("cannot install MFLUX from Apollo: " + self.install_hint)

    def detect(self) -> ProviderStatus:
        chosen = klein.engine()
        if chosen == "sdcpp":
            exe = str(sdcpp_setup.binary())
            return ProviderStatus(True, sdcpp_setup.TAG, exe, message=f"stable-diffusion.cpp ready ({exe})")
        if chosen is None:
            return ProviderStatus(False, missing=[
                f"MFLUX CLI not found at {mflux_bin()}; install mflux into ~/.venv/mlx315/bin, or install "
                "FLUX.2 Klein for stable-diffusion.cpp from Models & tools"])
        return ProviderStatus(True, "0.23.0", mflux_bin(), message=f"MFLUX ready ({mflux_bin()})")

    def run(self, ctx: StageContext) -> StageOutput:
        prompt = ctx.params["prompt"]
        seed = int(ctx.params.get("seed") or 1)
        width = int(ctx.params.get("width") or self.default_size)
        height = int(ctx.params.get("height") or self.default_size)
        steps = int(ctx.params.get("steps") or self.default_steps)
        out = ctx.work_dir / "concept.png"
        argv, env = klein.command(prompt, seed, steps, out, width=width, height=height, model=self.model)
        procs.run(argv, ctx.log, cwd=ctx.work_dir, env=env,
                  timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        if not out.exists():
            raise RuntimeError("no image was written; see the log")
        return StageOutput({"image": out}, kinds={"image": "image.png"},
                           model=self.model_name, seed=seed,
                           metadata={"size": [width, height], "steps": steps})


PROVIDERS = (MfluxFlux2,)
