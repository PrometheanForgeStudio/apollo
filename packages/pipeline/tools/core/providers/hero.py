"""Hero face: cut the head out of the source picture, and graft the head built from it onto the body.

The method and its maths are image-to-3dlab's (Apache-2.0; see THIRD_PARTY_NOTICES.md). Both steps
run in the AI venv (`ai_scripts/hero`); neither downloads anything.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from tools.core import procs
from tools.core import realesrgan_setup as esrgan
from tools.core.licensing import LicenceRecord
from tools.core.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput
from tools.lib.ai_defaults import mlx_venv_python

SCRIPT = Path(__file__).resolve().parents[1] / "ai_scripts" / "hero" / "run.py"
CODE = LicenceRecord("Hero face (image-to-3dlab)", "not-applicable", code_licence="Apache-2.0",
                     source_url="https://github.com/Bingeljell/image-to-3dlab")


class _Hero(Provider):
    kind = "python-worker"
    homepage = "https://github.com/Bingeljell/image-to-3dlab"
    install_hint = ("pip install trimesh rtree into ~/.venv/mlx315, and "
                    "python -m tools.core.realesrgan_setup --yes (67 MB)")
    modules: tuple[str, ...] = ()
    script = SCRIPT
    requirements = Requirements(min_memory_gb=8, disk_gb=1, evidence="seconds on an M1 Pro 16 GB")

    def detect(self) -> ProviderStatus:
        py = mlx_venv_python()
        code = f"import importlib.util as u; print(','.join(m for m in {self.modules!r} if not u.find_spec(m)))"
        try:
            out = subprocess.run([py, "-c", code], capture_output=True, text=True, timeout=30, check=True).stdout
        except (OSError, subprocess.SubprocessError) as e:
            return ProviderStatus(False, missing=[f"cannot probe the AI venv: {e}"])
        missing = [m for m in out.strip().split(",") if m] + self.missing_files()
        return ProviderStatus(not missing, "019edc4", str(SCRIPT), missing,
                              message="" if missing else f"{self.name} ready")

    def missing_files(self) -> list[str]:
        return []

    def _worker(self, ctx: StageContext, *args) -> str:
        """Run one step; its own message on failure, and what it was unsure of."""
        start = ctx.log.stat().st_size if ctx.log.exists() else 0
        try:
            procs.run([mlx_venv_python(), self.script, *args], ctx.log, cwd=ctx.work_dir, timeout_s=ctx.timeout_s,
                      cancelled=ctx.cancelled)
        except procs.ProcessFailed as e:
            why = [l for l in ctx.log.read_text(errors="replace")[start:].splitlines() if l.startswith("HERO_ERROR ")]
            raise RuntimeError(why[-1].removeprefix("HERO_ERROR ") if why else str(e)) from e
        return ctx.log.read_text(errors="replace")[start:]

    @staticmethod
    def _unsure(text: str) -> list[str]:
        return [l.removeprefix("HERO_UNSURE ") for l in text.splitlines() if l.startswith("HERO_UNSURE ")]


class HeadCrop(_Hero):
    order = 600
    id = "head-crop"
    name = "Hero face: head crop"
    modules = ("numpy", "PIL", "scipy", "torch", "trimesh")
    capabilities = [Capability("image.head-crop", "The head's part of the source picture, upscaled 4x",
                               inputs={"body": "mesh.glb", "rig": "mesh.glb", "cutout": "image.png"},
                               outputs={"image": "image.png", "report": "report.json"})]
    licences = [CODE, LicenceRecord("Real-ESRGAN x4plus weights", "commercial-clear", weights_licence="BSD-3-Clause",
                                    source_url="https://github.com/xinntao/Real-ESRGAN/blob/master/LICENSE",
                                    verified_on="2026-12-25")]

    def missing_files(self) -> list[str]:
        return [] if esrgan.installed() else [f"Real-ESRGAN weights ({esrgan.weights()})"]

    def run(self, ctx: StageContext) -> StageOutput:
        text = self._worker(ctx, "crop", "--body", ctx.inputs["body"], "--rig", ctx.inputs["rig"],
                            "--cutout", ctx.inputs["cutout"], "--weights", esrgan.weights(), "--out", ctx.work_dir)
        picture, report = ctx.work_dir / "head.png", ctx.work_dir / "crop.json"
        if not picture.is_file() or not report.is_file():
            raise RuntimeError("no head picture was written; see the log")
        return StageOutput({"image": picture, "report": report}, kinds={"image": "image.png", "report": "report.json"},
                           metadata={"unsure": self._unsure(text)}, model="RealESRGAN_x4plus")


class Upscale(_Hero):
    order = 620
    id = "upscale"
    name = "Upscale 4x"
    script = SCRIPT.with_name("enlarge.py")
    modules = ("numpy", "PIL", "torch")
    install_hint = "python -m tools.core.realesrgan_setup --yes (67 MB)"
    capabilities = [Capability("image.upscale", "A picture at four times its size",
                               inputs={"image": "image.png"}, outputs={"image": "image.png"})]
    licences = HeadCrop.licences[1:]

    def missing_files(self) -> list[str]:
        return [] if esrgan.installed() else [f"Real-ESRGAN weights ({esrgan.weights()})"]

    def run(self, ctx: StageContext) -> StageOutput:
        out = ctx.work_dir / "upscaled.png"
        self._worker(ctx, ctx.inputs["image"], esrgan.weights(), out)
        if not out.is_file():
            raise RuntimeError("no picture was written; see the log")
        return StageOutput({"image": out}, kinds={"image": "image.png"}, model="RealESRGAN_x4plus")


class HeadGraft(_Hero):
    order = 610
    id = "head-graft"
    name = "Hero face: graft"
    modules = ("numpy", "PIL", "scipy", "trimesh", "rtree")
    capabilities = [Capability("mesh.graft-head", "Swap the body's head for one built on its own",
                               inputs={"body": "mesh.glb", "head": "mesh.glb", "rig": "mesh.glb"},
                               outputs={"mesh": "mesh.glb", "report": "report.json"})]
    licences = [CODE]

    def run(self, ctx: StageContext) -> StageOutput:
        out = ctx.work_dir / "grafted.glb"
        cut = ctx.params.get("neck_cut")
        text = self._worker(ctx, "graft", *(["--neck-cut", str(cut)] if cut is not None else []), "--body", ctx.inputs["body"], "--rig", ctx.inputs["rig"],
                            "--cutout", ctx.inputs["cutout"], "--head", ctx.inputs["head"],
                            "--head-cutout", ctx.inputs["head_cutout"], "--crop", ctx.inputs["crop"], "--out", out)
        if not out.is_file():
            raise RuntimeError("no grafted model was written; see the log")
        return StageOutput({"mesh": out, "report": out.with_suffix(".json")},
                           kinds={"mesh": "mesh.glb", "report": "report.json"},
                           metadata={"unsure": self._unsure(text)})


__all__ = ["HeadCrop", "HeadGraft", "Upscale"]


PROVIDERS = (HeadCrop, HeadGraft, Upscale)
