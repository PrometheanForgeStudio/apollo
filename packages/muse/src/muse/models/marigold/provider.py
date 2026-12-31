"""Material maps estimated by Marigold, in the AI environment (`muse.models.marigold.install`)."""

from __future__ import annotations

import os
from pathlib import Path

from muse.models.marigold import install as pbr_setup
from hephaestus import procs
from hephaestus.components.python_env import ai_python
from hephaestus.licensing import LicenceRecord
from hephaestus.providers.contract import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput

SCRIPT = Path(__file__).resolve().parent / "run.py"


class MarigoldMaterial(Provider):
    order = 350
    id = "marigold"
    name = "Marigold material estimate"
    kind = "python-worker"
    homepage = "https://huggingface.co/prs-eth/marigold-iid-appearance-v1-1"
    generative_ai = True
    capabilities = [Capability("image.estimate-material", "Estimate a picture's albedo, roughness and metalness",
                               inputs={"image": "image.png"},
                               outputs={"albedo": "image.png", "roughness": "image.png", "metallic": "image.png"})]
    requirements = Requirements(accelerators=("metal", "cuda", "cpu"), min_memory_gb=16, disk_gb=3,
                                evidence="run on an Apple M1 Pro with 16 GB")
    licences = [LicenceRecord("Marigold IID Appearance v1.1", "conditional",
                              weights_licence="CreativeML OpenRAIL++-M", source_url=homepage,
                              verified_on="2026-12-30",
                              conditions=["The licence's use restrictions apply to what is made with it"])]

    def detect(self) -> ProviderStatus:
        left = pbr_setup.missing()
        return ProviderStatus(not left, location=str(pbr_setup.snapshot()), missing=left,
                              message="ready" if not left else "download Material maps on Models & tools")

    def run(self, ctx: StageContext) -> StageOutput:
        if pbr_setup.missing():
            raise RuntimeError("download Material maps on Models & tools, or run `apollo component install marigold`")
        out = ctx.work_dir.resolve() / "out"
        out.mkdir()
        seed = int(ctx.params.get("seed") or 0)
        procs.run([ai_python(), "-I", str(SCRIPT), str(pbr_setup.snapshot()), str(ctx.inputs["image"].resolve()),
                   str(out), str(int(ctx.params.get("steps") or 4)), str(seed), str(int(ctx.params.get("size") or 768))],
                  ctx.log, cwd=ctx.work_dir, env={**os.environ, "HF_HUB_OFFLINE": "1"},
                  timeout_s=ctx.timeout_s or 3600, cancelled=ctx.cancelled)
        return StageOutput({"albedo": out / "albedo.png", "roughness": out / "roughness.png",
                            "metallic": out / "metallicity.png"},
                           kinds={n: "image.png" for n in ("albedo", "roughness", "metallic")},
                           model="Marigold IID Appearance v1.1", seed=seed)


PROVIDERS = (MarigoldMaterial,)
