"""A design taken apart into layers: LayerD's matting and LaMa (`muse.models.layers.install`)."""

from __future__ import annotations

import json
from pathlib import Path

from muse.models.layers import install as layers_setup
from muse.models.vision import install as vision_setup
from hephaestus import procs
from hephaestus.components.python_env import ai_python
from hephaestus.licensing import LicenceRecord
from hephaestus.providers.contract import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput

SCRIPTS = Path(__file__).resolve().parents[1]
MOST = 6
OUTPUTS = [f"layer_{n}" for n in range(1, MOST + 1)] + ["background"]


class LayerDLayers(Provider):
    order = 370
    id = "layerd"
    name = "LayerD layers"
    kind = "python-worker"
    homepage = "https://github.com/CyberAgentAILab/LayerD"
    generative_ai = True
    capabilities = [Capability("image.layers", "Take a graphic design apart into layers",
                               inputs={"image": "image.png"}, outputs={name: "image.png" for name in OUTPUTS})]
    requirements = Requirements(accelerators=("metal", "cuda", "cpu"), min_memory_gb=16, disk_gb=2,
                                evidence="run on an Apple M1 Pro with 16 GB")
    licences = [
        LicenceRecord("LayerD matting weights", "commercial-clear", weights_licence="Apache-2.0",
                      source_url=f"https://huggingface.co/{layers_setup.REPO}", verified_on="2026-12-30"),
        LicenceRecord("LaMa (ONNX conversion)", "conditional", weights_licence="Apache-2.0",
                      source_url="https://huggingface.co/Carve/LaMa-ONNX", verified_on="2026-12-30",
                      conditions=["The terms of the pictures the original big-lama learned from were not verified"]),
    ]

    def detect(self) -> ProviderStatus:
        left = layers_setup.missing()
        return ProviderStatus(not left, location=str(layers_setup.snapshot()), missing=left,
                              message="ready" if not left else "download Layers on Models & tools")

    def run(self, ctx: StageContext) -> StageOutput:
        if layers_setup.missing():
            raise RuntimeError("download Layers on Models & tools, or run `apollo component install layers`")
        out = ctx.work_dir.resolve() / "out"
        out.mkdir()
        asked = ctx.work_dir.resolve() / "layers.json"
        asked.write_text(json.dumps({
            "image": str(ctx.inputs["image"].resolve()), "out": str(out), "most": MOST,
            "repo": layers_setup.REPO, "revision": layers_setup.REVISION, "lama": str(layers_setup.lama()),
            "vision_python": str(vision_setup.python()), "vision_script": str(SCRIPTS / "vision" / "run.py"),
        }), encoding="utf-8")
        procs.run([ai_python(), str(SCRIPTS / "layers" / "run.py"), str(asked)], ctx.log, cwd=ctx.work_dir,
                  timeout_s=ctx.timeout_s or 1800, cancelled=ctx.cancelled)
        made = {name: out / f"{name}.png" for name in OUTPUTS if (out / f"{name}.png").is_file()}
        return StageOutput(made, kinds={name: "image.png" for name in made}, model="LayerD + LaMa",
                           metadata={"layers": len(made) - 1})


PROVIDERS = (LayerDLayers,)
