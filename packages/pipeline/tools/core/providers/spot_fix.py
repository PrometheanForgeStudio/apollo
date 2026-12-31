"""Spot fix: repair the places a person marked on a finished model.

fill cuts the surface around a point and caps the opening (holes, pockets); smooth relaxes bumps
and ridges; repaint copies the source picture's pixels there again. Fill and smooth are followed
by a repaint when the model was made from a picture. Adapted from image-to-3dlab (Apache-2.0);
see THIRD_PARTY_NOTICES.md.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from tools.core import procs
from tools.core.licensing import LicenceRecord
from tools.core.providers import Capability, ProviderStatus, StageContext, StageOutput
from tools.core.providers.pixel_match import PixelMatch
from tools.lib.ai_defaults import mlx_venv_python

SCRIPT = Path(__file__).resolve().parents[1] / "ai_scripts" / "spot_fix" / "run.py"
MODES = ("fill", "smooth", "repaint")
SIZES = ("small", "medium", "large")      # 1.2 %, 2.5 % and 4.5 % of the model's height
STRENGTH = 0.6


def parse_spots(text: str) -> list[dict]:
    """"mode,x,y,z[,size[,strength]]; ..." with the point in the model's own glTF coordinates."""
    spots = []
    for item in filter(None, (part.strip() for part in str(text or "").split(";"))):
        fields = [f.strip() for f in item.split(",")]
        try:
            mode, point = fields[0], [float(v) for v in fields[1:4]]
            size = fields[4] if len(fields) > 4 else "medium"
            strength = float(fields[5]) if len(fields) > 5 else STRENGTH
        except ValueError:
            raise ValueError(f"a spot is mode,x,y,z,size: {item!r}") from None
        if mode not in MODES or size not in SIZES or len(point) != 3 or not 0.1 <= strength <= 1:
            raise ValueError(f"a spot is mode ({'/'.join(MODES)}),x,y,z,size ({'/'.join(SIZES)}): {item!r}")
        spots.append({"mode": mode, "point": point, "size": size, "strength": strength})
    if not spots:
        raise ValueError("mark at least one spot (spots)")
    return spots


class SpotFix(PixelMatch):
    order = 700
    id = "spot-fix"
    name = "Spot fix"
    capabilities = [Capability("mesh.patch-spot", "Repair marked places on a processed model",
                               inputs={"mesh": "mesh.glb", "report": "report.json", "views": "report.json"},
                               outputs={"mesh": "mesh.glb", "report": "report.json"})]
    licences = [LicenceRecord("Spot fix (image-to-3dlab)", "not-applicable", code_licence="Apache-2.0",
                              source_url="https://github.com/Bingeljell/image-to-3dlab")]

    def detect(self) -> ProviderStatus:
        status = super().detect()
        status.message = "Spot fix ready" if status.installed else status.message
        status.path = str(SCRIPT)
        return status

    def run(self, ctx: StageContext) -> StageOutput:
        spots = parse_spots(ctx.params.get("spots"))
        report = json.loads(Path(ctx.inputs["report"]).read_text(encoding="utf-8"))
        job = {"model": str(Path(ctx.inputs["mesh"]).resolve()), "spots": spots,
               "output": str((ctx.work_dir / "fixed.glb").resolve())}
        source = Path(ctx.inputs["views"])
        saved = json.loads(source.read_text(encoding="utf-8"))
        if saved and report.get("placement"):
            views = ctx.work_dir / "views"
            views.mkdir(parents=True, exist_ok=True)
            (views / "transforms.json").write_text(json.dumps(saved["transforms"]), encoding="utf-8")
            for frame, picture in zip(saved["transforms"]["frames"], saved["pictures"], strict=True):
                shutil.copy2(source.parent / picture, views / Path(frame["file_path"]).name)
            job.update(views=str(views.resolve()), placement=report["placement"])
        elif any(s["mode"] == "repaint" for s in spots):
            raise RuntimeError("repaint needs the picture's camera: this model was not made from a picture, "
                               "or was processed before spot fix existed")
        job_file = ctx.work_dir / "job.json"
        job_file.write_text(json.dumps(job), encoding="utf-8")
        procs.run([mlx_venv_python(), SCRIPT, job_file], ctx.log, cwd=ctx.work_dir,
                  timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        out = Path(job["output"])
        if not out.exists():
            raise RuntimeError("Spot fix wrote no model; see the log")
        done = next((json.loads(l[9:]) for l in ctx.log.read_text(errors="replace").splitlines()
                     if l.startswith("SPOT_FIX ")), [])
        if not any(r.get("cut") or r.get("smoothed") or r.get("repainted") for r in done):
            raise RuntimeError("no spot touched the model: check the points")
        report.setdefault("actions", []).append("spot fix: " + ", ".join(r["mode"] for r in done))
        fixed_report = ctx.work_dir / "process.json"
        fixed_report.write_text(json.dumps(report, indent=2), encoding="utf-8")
        return StageOutput({"mesh": out, "report": fixed_report},
                           kinds={"mesh": "mesh.glb", "report": "report.json"}, metadata={"spots": done})


PROVIDERS = (SpotFix,)
