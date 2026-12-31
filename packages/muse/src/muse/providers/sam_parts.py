"""A model cut into its parts: Blender's pictures of it, marked by SAM 2 (`muse.segment`)."""

from __future__ import annotations

import json
from pathlib import Path

from hephaestus import procs
from muse import segment
from hephaestus.components.python_env import ai_python
from hephaestus.providers import Capability, Requirements, StageContext, StageOutput
from muse.providers.blender import _Blender

SCRIPT = Path(__file__).resolve().parents[1] / "ai_scripts" / "parts" / "run.py"


class SamParts(_Blender):
    order = 410
    id = "sam-parts"
    name = "Parts by SAM 2"
    generative_ai = False
    capabilities = [Capability("mesh.split-parts", "Cut a model into the parts it looks made of",
                               inputs={"mesh": "mesh.glb"}, outputs={"mesh": "mesh.glb", "report": "report.json"})]
    requirements = Requirements(accelerators=("metal", "cuda", "cpu"), min_memory_gb=16, disk_gb=1,
                                evidence="run on an Apple M1 Pro with 16 GB")

    def detect(self):
        status = super().detect()
        if status.installed and not (ai_python() and segment.weights().is_file()):
            status.installed, status.missing = False, ["download SAM 2.1 on Models & tools"]
        return status

    def run(self, ctx: StageContext) -> StageOutput:
        if not segment.weights().is_file():
            raise RuntimeError("download SAM 2.1 on Models & tools, or run `apollo component install sam2`")
        views, labels = ctx.work_dir.resolve() / "views.npz", ctx.work_dir.resolve() / "labels.npy"
        source = str(ctx.inputs["mesh"].resolve())
        self._blend(ctx, "part_views.py", {"input": source, "output": str(views)})
        asked = ctx.work_dir.resolve() / "parts.json"
        asked.write_text(json.dumps({"views": str(views), "out": str(labels), "most": int(ctx.params["parts"]),
                                     "model": str(segment.weights().parent)}), encoding="utf-8")
        procs.run([ai_python(), str(SCRIPT), str(asked)], ctx.log, cwd=ctx.work_dir,
                  timeout_s=ctx.timeout_s or 3600, cancelled=ctx.cancelled)
        out = ctx.work_dir.resolve() / "parts.glb"
        report = self._blend(ctx, "split_parts.py", {"input": source, "labels": str(labels), "output": str(out)})
        said = ctx.work_dir / "parts-report.json"
        said.write_text(json.dumps(report, indent=2), encoding="utf-8")
        return StageOutput({"mesh": out, "report": said}, kinds={"mesh": "mesh.glb", "report": "report.json"},
                           model="SAM 2.1 large", metadata={"parts": len(report["parts"])})


PROVIDERS = (SamParts,)
