"""Stable Fast 3D: one cut-out picture -> textured GLB in seconds, with less fidelity.

Stability's Community License is free only under US$1M of annual revenue and asks commercial
users to register, so the provider is off until the person here agrees (`tools/core/optin.py`).
"""

from __future__ import annotations

import os
from pathlib import Path

from tools.core import optin, procs
from tools.core import sf3d_setup as setup
from tools.core.licensing import LicenceRecord
from tools.core.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput
from tools.core.providers.pixal3d import has_alpha

SCRIPT = Path(__file__).resolve().parents[1] / "ai_scripts" / "sf3d" / "generate.py"


class StableFast3D(Provider):
    order = 80
    id = "sf3d"
    name = "Stable Fast 3D"
    kind = "local-process"
    homepage = "https://github.com/Stability-AI/stable-fast-3d"
    generative_ai = True
    opt_in = optin.SF3D.id
    install_hint = "agree to the licence, then python -m tools.core.sf3d_setup --yes (about 6.5 GB)"
    capabilities = [Capability("mesh.generate.from-image", "Textured GLB from one cut-out picture, quickly",
                               inputs={"image": "image.png", "seed": "int"}, outputs={"mesh": "mesh.glb"})]
    requirements = Requirements(os=("macos", "linux"), accelerators=("metal", "rocm"), min_memory_gb=16, disk_gb=7,
                                evidence="Not run by Apollo (the weights are gated)")
    licences = [
        LicenceRecord("Stable Fast 3D code and weights (Stability AI)", "conditional",
                      weights_licence="Stability AI Community License",
                      source_url=optin.SF3D.licence_url, verified_on="2026-12-18",
                      conditions=["Free only under US$1M annual revenue; above it, a licence from Stability",
                                  "Register for commercial use with Stability", "Show \"Powered by Stability AI\""]),
    ]

    def detect(self) -> ProviderStatus:
        missing = setup.missing()
        if not optin.accepted(self.opt_in):
            missing = ["off until you agree to its licence", *missing]
        return ProviderStatus(not missing, setup.COMMIT[:7], str(setup.engine_dir()), missing,
                              message="" if missing else "Stable Fast 3D ready")

    def run(self, ctx: StageContext) -> StageOutput:
        agreed = optin.accepted(self.opt_in)
        if not agreed:
            raise RuntimeError("Stable Fast 3D is off: agree to its licence first")
        status = self.detect()
        if not status.installed:
            raise RuntimeError("; ".join(status.missing))
        image = Path(ctx.inputs["image"]).resolve()
        if not has_alpha(image):
            raise RuntimeError("Stable Fast 3D needs a cut-out picture (transparent background)")
        seed = int(ctx.params.get("seed") if ctx.params.get("seed") is not None else 42)
        out = ctx.work_dir.resolve() / "sf3d.glb"
        env = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}
        env.update(PYTHONUNBUFFERED="1", HF_HUB_OFFLINE="1")     # a run never downloads
        repo, revision, _, _ = setup.WEIGHTS[0]
        procs.run([setup.python(), SCRIPT, image, out, "--code", setup.code_dir(),
                   "--model", setup.snapshot(repo, revision), "--seed", str(seed)],
                  ctx.log, cwd=ctx.work_dir, env=env, timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        if not out.exists():
            raise RuntimeError("Stable Fast 3D finished but wrote no GLB; see the log")
        return StageOutput({"mesh": out}, kinds={"mesh": "mesh.glb"}, model="stable-fast-3d", seed=seed,
                           metadata={"code_commit": setup.COMMIT, "revision": revision, "opted_in": agreed})


__all__ = ["StableFast3D"]


PROVIDERS = (StableFast3D,)
