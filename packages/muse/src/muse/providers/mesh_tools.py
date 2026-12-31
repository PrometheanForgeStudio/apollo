"""The mesh operations of workflow nodes: placing, sizing, closing, UVs, texture maps and other
file formats. Blender does them, headless; STL is written by Apollo itself."""

from __future__ import annotations

from hephaestus import procs
from muse import threemf
from muse.outputs.blender import KILN
from hephaestus.providers import Capability, Requirements, StageContext, StageOutput
from muse.providers.blender import _Blender, script_error

MAPS = ("base_color", "roughness", "metallic", "normal", "ao")
FORMATS = ("fbx", "stl", "usdz")

# capability -> (what it does, the script's operation)
_MESH = {"mesh.origin": ("Move a model's origin", "origin"),
         "mesh.face": ("Turn a model's front toward an axis", "face"),
         "mesh.level": ("Stand a tilted model upright", "level"),
         "mesh.fit": ("Scale a model to a size", "fit"),
         "mesh.watertight": ("Close a model's holes by remeshing it", "watertight"),
         "mesh.unwrap": ("Make a model new UVs", "unwrap"),
         "mesh.bake": ("Bake a model's detail onto a lighter copy of it", "bake"),
         "mesh.attach": ("Put one model on a side of another", "attach"),
         "mesh.check-pose": ("Say whether a character stands as a rig wants it", "pose")}


SIDES = ("front", "right", "back", "left")


class BlenderMeshTools(_Blender):
    order = 630
    id = "blender-mesh-tools"
    name = "Blender mesh tools"
    capabilities = [
        *(Capability(name, does, inputs={"mesh": "mesh.glb"}, outputs={"mesh": "mesh.glb", "report": "report.json"})
          for name, (does, _) in _MESH.items()),
        Capability("mesh.apply-motion", "Play a motion file on a rigged model",
                   inputs={"mesh": "mesh.glb", "motion": "motion.bvh"},
                   outputs={"mesh": "mesh.glb", "report": "report.json"}),
        Capability("mesh.project-views", "Paint a model's colour from pictures of its sides",
                   inputs={"mesh": "mesh.glb", **{v: "image.png" for v in SIDES}},
                   outputs={"mesh": "mesh.glb", "report": "report.json"}),
        Capability("mesh.relief", "Make a relief slab from a picture", inputs={"image": "image.png"},
                   outputs={"mesh": "mesh.glb", "report": "report.json"}),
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
        if ctx.capability == "mesh.apply-motion":
            return self._motion(ctx)
        args = {**ctx.params}
        if "mesh" in ctx.inputs:
            args["input"] = str(ctx.inputs["mesh"])
        if other := ctx.inputs.get("low") or ctx.inputs.get("part"):
            args["other"] = str(other)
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
            if ctx.capability == "mesh.project-views":
                args.update(op="project", map=ctx.params.get("map") or "base_color", views={v: str(ctx.inputs[v]) for v in SIDES if v in ctx.inputs})
            elif ctx.capability == "mesh.relief":
                args.update(op="relief", image=str(ctx.inputs["image"]))
            else:
                args["op"] = _MESH[ctx.capability][1]
        made = self._tool(ctx, args)
        return StageOutput({"mesh": out, "report": report},
                           kinds={"mesh": "mesh.glb", "report": "report.json"}, metadata=made)

    def _motion(self, ctx: StageContext) -> StageOutput:
        out, report = ctx.work_dir / "model.glb", ctx.work_dir / "blender-report.json"
        try:
            made = self._blend(ctx, "apply_motion.py", {
                "input": str(ctx.inputs["mesh"]), "motion": str(ctx.inputs["motion"]), "output": str(out),
                "name": str(ctx.params.get("name") or "motion"), "clip": str(ctx.params.get("clip") or "")})
        except procs.ProcessFailed as e:
            raise RuntimeError(script_error(e.tail) or str(e)) from None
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


PROVIDERS = (BlenderMeshTools,)
