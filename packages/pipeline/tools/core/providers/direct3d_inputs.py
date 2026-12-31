"""What upstream feeds Direct3D-V3: VecShape's coarse mesh and a normal map drawn by Qwen-Image.

Both run in Direct3D-V3's environment (`tools.core.direct3d_setup --vecshape`, `--qwen`) and both are
off until the person approves their licence warning (`tools/core/optin.py`).
"""

from __future__ import annotations

from pathlib import Path

from tools.core import direct3d_setup as setup
from tools.core import optin, procs
from tools.core.licensing import LicenceRecord
from tools.core.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput
from tools.core.providers.pixal3d import has_alpha

SCRIPTS = Path(__file__).resolve().parents[1] / "ai_scripts" / "direct3d"
ROOT = "https://huggingface.co/"
EVIDENCE = "Not run by Apollo. Upstream gives no memory figure"


class _Input(Provider):
    """One of the two models: the same environment, approval and picture."""

    kind = "local-process"
    generative_ai = True
    extra = ""            # its name in `direct3d_setup.EXTRAS`
    requirements = Requirements(os=("linux",), accelerators=("cuda",), evidence=EVIDENCE)

    def detect(self) -> ProviderStatus:
        ready = not setup.missing() and setup.extra_marker(self.extra).is_file()
        missing = [] if ready else ["code, Python environment and weights"]
        if not optin.accepted(self.opt_in):
            missing = ["off until you agree to its licence", *missing]
        return ProviderStatus(not missing, setup.COMMIT[:7], str(setup.engine_dir()), missing,
                              message="" if missing else f"{self.name} ready")

    def _call(self, ctx: StageContext, script: str, out_name: str, *flags) -> tuple[Path, int]:
        if not optin.accepted(self.opt_in):
            raise RuntimeError(f"{self.name} is off: agree to its licence first")
        status = self.detect()
        if not status.installed:
            raise RuntimeError("; ".join(status.missing))
        image = Path(ctx.inputs["image"]).resolve()
        if not has_alpha(image):
            raise RuntimeError(f"{self.name} needs a cut-out picture (transparent background)")
        seed = int(ctx.params["seed"]) if ctx.params.get("seed") is not None else 2026
        work = ctx.work_dir.resolve()
        out = work / out_name
        procs.run([setup.python(), SCRIPTS / script, image, out, "--seed", str(seed), *flags],
                  ctx.log, cwd=work, env=setup.environment(), timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        if not out.exists():
            raise RuntimeError(f"{self.name} finished but wrote nothing; see the log")
        return out, seed


class VecShape(_Input):
    order = 50
    id = "vecshape"
    name = "VecShape"
    homepage = "https://github.com/DreamTechAI/VecShape"
    extra = "vecshape"
    opt_in = "direct3d-vecshape"
    install_hint = "agree to the licence, then python -m tools.core.direct3d_setup --yes --vecshape"
    capabilities = [Capability("mesh.generate.coarse", "A rough mesh from a cut-out picture, for Direct3D-V3",
                               inputs={"image": "image.png", "seed": "int"}, outputs={"mesh": "mesh.glb"})]
    licences = [
        LicenceRecord("VecShape code adapted from FlashVDM (Tencent)", "territory-restricted",
                      code_licence="Tencent Hunyuan FlashVDM Community License",
                      output_terms="Outputs may not be used or distributed outside the licensed territory",
                      source_url=optin.VECSHAPE.licence_url, verified_on="2026-12-31",
                      conditions=["Not licensed in the European Union, the United Kingdom or South Korea: do not "
                                  "use or distribute it, or anything made with it, there",
                                  "Do not use its outputs to improve another AI model"]),
        LicenceRecord("VecShape weights (wushuang98)", "commercial-clear", weights_licence="MIT",
                      source_url=ROOT + setup.VECSHAPE_REPO, verified_on="2026-12-31"),
        LicenceRecord("DINOv2 encoder", "commercial-clear", weights_licence="Apache-2.0",
                      source_url=ROOT + setup.DINOV2_REPO, verified_on="2026-12-31"),
    ]

    def run(self, ctx: StageContext) -> StageOutput:
        models = setup.engine_dir() / "models"
        out, seed = self._call(ctx, "coarse.py", "coarse.glb", "--model", models / "vecshape",
                               "--encoder", models / "dinov2")
        return StageOutput({"mesh": out}, kinds={"mesh": "mesh.glb"}, model="VecShape", seed=seed,
                           metadata={"revision": setup.VECSHAPE_REVISION, "opted_in": optin.accepted(self.opt_in)})


class Direct3DNormals(_Input):
    order = 60
    id = "direct3d-normals"
    name = "Qwen-Image 2.1 Turbo"
    homepage = ROOT + setup.QWEN_REPO
    extra = "qwen"
    opt_in = "direct3d-qwen"
    install_hint = "agree to the licence, then python -m tools.core.direct3d_setup --yes --qwen"
    capabilities = [Capability("image.draw-normal-map",
                               "A surface normal map of a cut-out picture, for Direct3D-V3",
                               inputs={"image": "image.png", "seed": "int"}, outputs={"image": "image.png"})]
    licences = [
        LicenceRecord("Qwen-Image-2.1-Turbo weights", "non-commercial", weights_licence="Qwen Research License",
                      conditions=["Built with Qwen"], source_url=optin.DIRECT3D_QWEN.licence_url,
                      verified_on="2026-12-31"),
    ]

    def run(self, ctx: StageContext) -> StageOutput:
        out, seed = self._call(ctx, "normal_map.py", "normal.png", "--code", setup.checkout(),
                               "--model", setup.engine_dir() / "models" / "qwen")
        return StageOutput({"image": out}, kinds={"image": "image.png"}, model="Qwen-Image-2.1-Turbo", seed=seed,
                           metadata={"revision": setup.QWEN_REVISION, "opted_in": optin.accepted(self.opt_in)})


__all__ = ["Direct3DNormals", "VecShape"]


PROVIDERS = (VecShape, Direct3DNormals)
