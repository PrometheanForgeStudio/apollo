"""Pictures to sprites (`ai_scripts/sprite`), in the AI venv. No model and no download."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from tools.core import procs
from tools.core.licensing import LicenceRecord
from tools.core.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput
from tools.lib.ai_defaults import mlx_venv_python

SCRIPT = Path(__file__).resolve().parents[1] / "ai_scripts" / "sprite" / "run.py"


class SpriteProcess(Provider):
    order = 640
    id = "sprite-process"
    name = "Sprite processing"
    kind = "python-worker"
    homepage = "docs/PIPELINES.md"
    generative_ai = False
    capabilities = [Capability("image.sprites", "Trim, split, resize, palette and pack pictures into sprites",
                               inputs={"image_1": "image.png"},
                               outputs={"atlas": "image.png", "report": "report.json"})]
    requirements = Requirements(os=("macos", "linux", "windows"), accelerators=("cpu",), min_memory_gb=2,
                                disk_gb=1, evidence="seconds, on the CPU")
    install_hint = "Install the AI Python environment and packages from Models & tools > Downloads"
    licences = [LicenceRecord("Pillow", "not-applicable", code_licence="HPND",
                              source_url="https://python-pillow.org/", verified_on="2026-12-19")]

    def detect(self) -> ProviderStatus:
        code = "import importlib.util as u; print(','.join(m for m in ('numpy','PIL','scipy','cv2') if not u.find_spec(m)))"
        try:
            out = subprocess.run([mlx_venv_python(), "-c", code], capture_output=True, text=True, timeout=30,
                                 check=True).stdout
        except (OSError, subprocess.SubprocessError) as e:
            return ProviderStatus(False, missing=[f"cannot probe the AI venv: {e}"])
        missing = [m for m in out.strip().split(",") if m]
        return ProviderStatus(not missing, "1", str(SCRIPT), missing,
                              message="" if missing else "sprite processing ready")

    def run(self, ctx: StageContext) -> StageOutput:
        p = ctx.params
        pictures = [ctx.inputs[k] for k in sorted((k for k in ctx.inputs if k.startswith("image_")),
                                                  key=lambda k: int(k.rsplit("_", 1)[1]))]
        flags = [f for f, on in (("--transparent", p["transparent"]), ("--split", p["split"]),
                                 ("--pixel", p["pixel"]), ("--square", p["square"])) if on]
        for flag, value in (("--size", p["size"]), ("--colours", p["colours"]), ("--padding", p["padding"]),
                            ("--block", p.get("block")),
                            ("--lattice", p.get("lattice"))):
            if value is not None:
                flags += [flag, str(value)]
        if "placement" in ctx.inputs:
            # The trimmed parts sit beside placement.json, in the folder of the stage that placed them.
            flags += ["--placement", str(ctx.inputs["placement"])]
        if p.get("svg"):
            flags.append("--svg")
        start = ctx.log.stat().st_size if ctx.log.exists() else 0
        try:
            procs.run([mlx_venv_python(), SCRIPT, *pictures, "--out", ctx.work_dir, *flags], ctx.log,
                      cwd=ctx.work_dir, timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        except procs.ProcessFailed as e:
            why = [l for l in ctx.log.read_text(errors="replace")[start:].splitlines() if l.startswith("SPRITE_ERROR ")]
            raise RuntimeError(why[-1].removeprefix("SPRITE_ERROR ") if why else str(e)) from e
        report = ctx.work_dir / "report.json"
        if not report.is_file():
            raise RuntimeError("no sprites were written; see the log")
        names = [s["name"] for s in json.loads(report.read_text(encoding="utf-8"))["sprites"]]
        sprites = [ctx.work_dir / f"{n}.png" for n in names]
        files = {"atlas": ctx.work_dir / "atlas.png", "atlas_map": ctx.work_dir / "atlas.json", "report": report,
                 **{s.stem: s for s in sprites}}
        kinds = {k: "image.png" for k in files}
        kinds.update(atlas_map="report.json", report="report.json")
        for drawn in sorted(ctx.work_dir.glob("*.svg")):
            files[f"{drawn.stem}_svg"], kinds[f"{drawn.stem}_svg"] = drawn, "image.svg"
        return StageOutput(files, kinds=kinds, metadata={"sprites": len(sprites)})


__all__ = ["SpriteProcess"]


PROVIDERS = (SpriteProcess,)
