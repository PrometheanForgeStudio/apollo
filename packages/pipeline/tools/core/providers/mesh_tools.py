"""The mesh operations of workflow nodes: placing, sizing, closing, UVs, texture maps and other
file formats. Blender does them, headless; STL is written by Apollo itself."""

from __future__ import annotations

from tools.core import procs, threemf
from tools.core.outputs.blender import KILN
from tools.core.providers import Capability, Requirements, StageContext, StageOutput
from tools.core.providers.blender import _Blender, script_error

MAPS = ("base_color", "roughness", "metallic", "normal", "ao")
FORMATS = ("fbx", "stl", "usdz")

# capability -> (what it does, the script's operation)
_MESH = {"mesh.origin": ("Move a model's origin", "origin"),
         "mesh.face": ("Turn a model's front toward an axis", "face"),
         "mesh.level": ("Stand a tilted model upright", "level"),
         "mesh.fit": ("Scale a model to a size", "fit"),
         "mesh.watertight": ("Close a model's holes by remeshing it", "watertight"),
         "mesh.unwrap": ("Make a model new UVs", "unwrap")}


class BlenderMeshTools(_Blender):
    id = "blender-mesh-tools"
    name = "Blender mesh tools"
    capabilities = [
        *(Capability(name, does, inputs={"mesh": "mesh.glb"}, outputs={"mesh": "mesh.glb", "report": "report.json"})
          for name, (does, _) in _MESH.items()),
        Capability("mesh.extract-textures", "Save a model's texture maps as pictures",
                   inputs={"mesh": "mesh.glb"},
                   outputs={**{m: "image.png" for m in MAPS}, "report": "report.json"}),
        Capability("mesh.apply-textures", "Give a model a material made of texture maps",
                   inputs={"mesh": "mesh.glb", **{m: "image.png" for m in MAPS}},
                   outputs={"mesh": "mesh.glb", "report": "report.json"}),
        Capability("mesh.convert", "Write a model as FBX, STL or USDZ",
                   inputs={"mesh": "mesh.glb"}, outputs={"file": "mesh.fbx", "report": "report.json"}),
    ]
    requirements = Requirements(min_memory_gb=2, disk_gb=1,
                                evidence="Blender's own minimums; memory grows with mesh size")

    def run(self, ctx: StageContext) -> StageOutput:
        if ctx.capability == "mesh.convert":
            return self._convert(ctx)
        args = {**ctx.params, "input": str(ctx.inputs["mesh"])}
        report = ctx.work_dir / "blender-report.json"
        if ctx.capability == "mesh.extract-textures":
            args.update(op="extract", output=str(ctx.work_dir))
            made = self._tool(ctx, args)
            files = {m: ctx.work_dir / f"{m}.png" for m in MAPS}
            return StageOutput({**files, "report": report},
                               kinds={**{m: "image.png" for m in MAPS}, "report": "report.json"}, metadata=made)
        out = ctx.work_dir / "model.glb"
        args["output"] = str(out)
        if ctx.capability == "mesh.apply-textures":
            args.update(op="apply", maps={m: str(ctx.inputs[m]) for m in MAPS if m in ctx.inputs})
        else:
            args["op"] = _MESH[ctx.capability][1]
        made = self._tool(ctx, args)
        return StageOutput({"mesh": out, "report": report},
                           kinds={"mesh": "mesh.glb", "report": "report.json"}, metadata=made)

    def _tool(self, ctx: StageContext, args: dict) -> dict:
        try:
            return self._blend(ctx, "mesh_tools.py", args)
        except procs.ProcessFailed as e:
            raise RuntimeError(script_error(e.tail) or str(e)) from None

    def _convert(self, ctx: StageContext) -> StageOutput:
        to = ctx.params.get("format")
        if to not in FORMATS:
            raise ValueError(f"format is one of {', '.join(FORMATS)}")
        out = ctx.work_dir / f"model.{to}"
        if to == "stl":
            threemf.glb_to_stl(ctx.inputs["mesh"], out)
        else:
            status = self.detect()
            if not status.installed:
                raise RuntimeError("; ".join(status.missing))
            procs.run([status.location, "-b", "--factory-startup", "--python-exit-code", "1", "--python",
                       KILN / f"glb_to_{to}.py", "--", ctx.inputs["mesh"], out],
                      ctx.log, cwd=ctx.work_dir, timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        if not out.is_file() or not out.stat().st_size:
            raise RuntimeError(f"no {to.upper()} was written; see the log")
        report = ctx.work_dir / "convert.json"
        report.write_text(__import__("json").dumps({"format": to, "bytes": out.stat().st_size}), encoding="utf-8")
        return StageOutput({"file": out, "report": report}, kinds={"file": f"mesh.{to}", "report": "report.json"})
