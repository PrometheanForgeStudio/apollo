"""Draw one part of a picture whole (FLUX.2 klein edit), and put drawn parts back in place (SAM 2)."""
from __future__ import annotations

import json
from pathlib import Path

from hephaestus import procs
from muse import segment
from hephaestus.licensing import LicenceRecord
from hephaestus.progress import diffusion_step
from hephaestus.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput
from muse.providers.pixelize import SCRIPT as PREPARE
from muse.lib.ai_defaults import default_ai_env, mflux_bin, mlx_venv_python

PLACE = Path(__file__).resolve().parents[1] / "ai_scripts" / "place_parts.py"
PROMPT = ("Show only the {what} of the subject in this image, on its own, drawn whole from end to end, "
          "including what was hidden behind other things. Same art style, colours, outline and viewing angle. "
          "Nothing else in the picture, plain white background.")


class DrawPart(Provider):
    order = 660
    id = "mflux-part"
    progress = staticmethod(diffusion_step)
    name = "Part drawing (FLUX.2 klein)"
    kind = "python-worker"
    homepage = "docs/PIPELINES.md"
    generative_ai = True
    capabilities = [Capability("image.part", "Draw one part of a picture on its own, complete",
                               inputs={"image": "image.png"}, outputs={"image": "image.png"})]
    requirements = Requirements(os=("macos",), accelerators=("cpu",), min_memory_gb=16, recommended_memory_gb=24,
                                disk_gb=1, evidence="measured: 50-140 s a part on a 16 GB Mac")
    install_hint = "Install FLUX.2 klein and MFLUX from Models & tools > Downloads"
    licences = [LicenceRecord("FLUX.2-klein-4B weights", "commercial-clear", weights_licence="Apache-2.0",
                              source_url="https://huggingface.co/black-forest-labs/FLUX.2-klein-4B",
                              verified_on="2026-12-18")]

    def detect(self) -> ProviderStatus:
        exe = mflux_bin("mflux-generate-flux2-edit")
        here = Path(exe).exists()
        return ProviderStatus(here, "1", exe, [] if here else ["mflux in the AI environment"],
                              message="part drawing ready" if here else "")

    def run(self, ctx: StageContext) -> StageOutput:
        procs.run([mlx_venv_python(), PREPARE, ctx.inputs["image"], "--canvas", "64", "--out", ctx.work_dir],
                  ctx.log, cwd=ctx.work_dir, timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        out, seed = ctx.work_dir / "part.png", int(ctx.params["seed"])
        procs.run([mflux_bin("mflux-generate-flux2-edit"), "--image-paths", ctx.work_dir / "input.png",
                   "--prompt", PROMPT.format(what=ctx.params["what"]), "--seed", str(seed), "--width", "512",
                   "--height", "512", "--steps", "4", "--output", out], ctx.log, cwd=ctx.work_dir,
                  env=default_ai_env(), timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        if not out.exists():
            raise RuntimeError("MFLUX finished but wrote no image; see the log")
        return StageOutput({"image": out}, kinds={"image": "image.png"}, model="FLUX.2-klein-4B", seed=seed)


class PlaceParts(Provider):
    order = 670
    id = "place-parts"
    name = "Part placement (SAM 2.1)"
    kind = "python-worker"
    homepage = f"https://huggingface.co/{segment.REPO}"
    generative_ai = False
    capabilities = [Capability("image.place-parts", "Fit separately drawn parts onto the whole picture",
                               inputs={"reference": "image.png"}, outputs={"placement": "report.json"})]
    requirements = Requirements(os=("macos", "linux", "windows"), accelerators=("cpu",), min_memory_gb=8,
                                disk_gb=1, evidence="measured: 5-20 s a part on a 16 GB Mac")
    install_hint = "Install the AI Python packages (and SAM 2.1 for better placing) from Models & tools > Downloads"
    licences = [LicenceRecord("SAM 2.1 large", "commercial-clear", code_licence="Apache-2.0",
                              weights_licence="Apache-2.0", source_url=f"https://huggingface.co/{segment.REPO}",
                              verified_on="2026-12-25")]

    def detect(self) -> ProviderStatus:
        here = segment.weights().is_file()
        return ProviderStatus(True, "1", str(PLACE),
                              message="placement ready" if here else "placement ready, by outline only (no SAM 2)")

    def run(self, ctx: StageContext) -> StageOutput:
        parts = [{**part, "image": str(ctx.inputs[f"part_{part['name']}"])} for part in ctx.params["parts"]]
        spec = ctx.work_dir / "parts.json"
        spec.write_text(json.dumps(parts), encoding="utf-8")
        with_sam = ["--model", segment.REPO, "--revision", segment.REVISION] if segment.weights().is_file() else []
        procs.run([mlx_venv_python(), PLACE, ctx.inputs["reference"], "--parts", spec, "--out", ctx.work_dir,
                   *with_sam], ctx.log, cwd=ctx.work_dir, timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        placement = ctx.work_dir / "placement.json"
        if not placement.is_file():
            raise RuntimeError("the parts were not placed; see the log")
        # The trimmed parts: what the studio moves about, and what a later run assembles.
        files = {"placement": placement, **{p["name"]: ctx.work_dir / f"{p['name']}.png" for p in parts}}
        kinds = {k: "image.png" for k in files}
        kinds["placement"] = "report.json"
        return StageOutput(files, kinds=kinds)


__all__ = ["DrawPart", "PlaceParts"]


PROVIDERS = (DrawPart, PlaceParts)
