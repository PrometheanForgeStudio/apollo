"""MFLUX (mflux-community): FLUX.2 Klein text-to-image on Apple Silicon via MLX.

Generates a concept image from a brief. Weights are downloaded once from
black-forest-labs/FLUX.2-klein-4B into the Hugging Face cache on first run.
"""

from __future__ import annotations

from pathlib import Path

from tools.core import procs
from tools.core.licensing import LicenceRecord
from tools.core.progress import diffusion_step
from tools.core.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput
from tools.lib.ai_defaults import default_ai_env, mflux_bin


class MfluxFlux2(Provider):
    id = "mflux-flux2"
    progress = staticmethod(diffusion_step)
    name = "MFLUX FLUX.2 Klein 4B"
    kind = "python-worker"
    homepage = "https://github.com/mflux-community/mflux"
    generative_ai = True
    capabilities = [Capability(
        "image.generate",
        "Concept image from a text brief (FLUX.2 Klein 4B via MFLUX/MLX)",
        inputs={"prompt": "text", "seed": "int", "width": "int", "height": "int"},
        outputs={"image": "image.png"},
    )]
    requirements = Requirements(
        os=("macos",), accelerators=("cpu",),
        min_memory_gb=16, recommended_memory_gb=24, disk_gb=6, network=True,
        evidence="MFLUX README; measured here: ~10.5 GB peak MLX memory, ~23 s for 512x512 on M1 Pro 16 GB",
    )
    install_hint = ("Install MFLUX yourself into ~/.venv/mlx315/bin (pip install mflux); it downloads "
                    "FLUX.2-klein-4B weights (~6 GB) from Hugging Face on first run — Apollo never downloads them")
    licences = [
        LicenceRecord("MFLUX", "not-applicable", code_licence="MIT",
                      source_url="https://github.com/mflux-community/mflux", verified_on="2026-12-18"),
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
        exe = mflux_bin()
        if not Path(exe).exists():
            return ProviderStatus(
                False, missing=[f"MFLUX CLI not found at {exe}; install mflux into ~/.venv/mlx315/bin"])
        return ProviderStatus(True, "0.23.0", exe, message=f"MFLUX ready ({exe})")

    def run(self, ctx: StageContext) -> StageOutput:
        exe = mflux_bin()
        prompt = ctx.params["prompt"]
        seed = int(ctx.params.get("seed") or 1)
        width = int(ctx.params.get("width") or 512)
        height = int(ctx.params.get("height") or 512)
        steps = int(ctx.params.get("steps") or 4)
        out = ctx.work_dir / "concept.png"
        procs.run([exe, "--prompt", prompt, "--seed", str(seed), "--width", str(width),
                   "--height", str(height), "--steps", str(steps), "--output", str(out)],
                  ctx.log, cwd=ctx.work_dir, env=default_ai_env(),
                  timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        if not out.exists():
            raise RuntimeError("MFLUX finished but wrote no image; see the log")
        return StageOutput({"image": out}, kinds={"image": "image.png"},
                           model="FLUX.2-klein-4B", seed=seed,
                           metadata={"size": [width, height], "steps": steps})
