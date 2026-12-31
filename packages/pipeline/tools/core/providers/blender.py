"""Blender, headless: deterministic procedural props, and mesh processing for game engines.

Runs `blender -b --factory-startup --python <script> -- '<json>'`: no user add-ons or startup
scripts, only Apollo's own scripts in tools/core/blender_scripts/.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from tools.core import glb, locate, polyhaven, procs
from tools.core import finishes
from tools.core.storage import write_json
from tools.core.licensing import LicenceRecord
from tools.core.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput

SCRIPTS = Path(__file__).resolve().parents[1] / "blender_scripts"
RECIPES = ("crate", "barrel", "rock", "pallet", "sack", "lantern", "crystal")

BLENDER_LICENCE = LicenceRecord(
    "Blender", "not-applicable", code_licence="GPL-2.0-or-later",
    output_terms="Output you create with Blender is yours (blender.org/about/license)",
    source_url="https://www.blender.org/about/license/", verified_on="2026-12-18")


def blender_exe() -> str | None:
    return locate.find("blender", env_var="APOLLO_BLENDER")


@lru_cache(maxsize=4)
def _version(exe: str) -> str | None:
    import subprocess
    try:
        out = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=60).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    m = re.search(r"Blender (\d+\.\d+(?:\.\d+)?)", out)
    return m.group(1) if m else None


class _Blender(Provider):
    kind = "blender"
    homepage = "https://www.blender.org/"
    licences = [BLENDER_LICENCE]

    def detect(self) -> ProviderStatus:
        exe = blender_exe()
        if not exe:
            return ProviderStatus(False, missing=["Blender not found (install Blender 4.2+ or set APOLLO_BLENDER)"])
        version = _version(exe)
        if not version:
            return ProviderStatus(False, location=exe, missing=[f"{exe} did not report a version"])
        major, minor = (int(x) for x in version.split(".")[:2])
        if (major, minor) < (4, 2):
            return ProviderStatus(False, version, exe, [f"Blender {version} is older than 4.2"])
        return ProviderStatus(True, version, exe, message=f"Blender {version}")

    def _blend(self, ctx: StageContext, script: str, args: dict) -> dict:
        status = self.detect()
        if not status.installed:
            raise RuntimeError("; ".join(status.missing))
        report = ctx.work_dir / "blender-report.json"
        report.unlink(missing_ok=True)   # one stage may run several scripts: never read the last one's
        args = {**args, "report": str(report)}
        procs.run([status.location, "-b", "--factory-startup", "--python-exit-code", "1",
                   "--python", SCRIPTS / script, "--", json.dumps(args)],
                  ctx.log, cwd=ctx.work_dir, timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        if not report.exists():
            raise RuntimeError(f"Blender ran {script} but wrote no report; see the log")
        return json.loads(report.read_text())


class BlenderProcedural(_Blender):
    order = 20
    id = "blender-procedural"
    name = "Blender procedural props"
    capabilities = [Capability("mesh.generate.procedural",
                               "Build a prop from a recipe, deterministically from a seed",
                               inputs={"recipe": "|".join(RECIPES), "seed": "int", "height_m": "float", "name": "text"},
                               outputs={"mesh": "mesh.glb"})]
    requirements = Requirements(min_memory_gb=2, disk_gb=1,
                                evidence="Blender's own minimums; recipes run on CPU in seconds")

    def run(self, ctx: StageContext) -> StageOutput:
        recipe = ctx.params.get("recipe") or "crate"
        if recipe not in RECIPES:
            raise ValueError(f"recipe {recipe!r}: choose one of {', '.join(RECIPES)}")
        seed = int(ctx.params.get("seed") or 1)
        out = ctx.work_dir / f"{recipe}.glb"
        report = self._blend(ctx, "procedural_prop.py", {
            "recipe": recipe, "seed": seed, "height_m": float(ctx.params.get("height_m") or 1.0),
            "name": ctx.params.get("name") or recipe, "output": str(out)})
        return StageOutput({"mesh": out, "report": ctx.work_dir / "blender-report.json"},
                           kinds={"mesh": "mesh.glb", "report": "report.json"},
                           metadata=report, model=f"recipe:{recipe}", seed=seed)


class BlenderThumbnail(_Blender):
    order = 130
    id = "blender-thumbnail"
    name = "Blender thumbnail render"
    capabilities = [Capability("render.preview.png",
                               "Render a square PNG thumbnail of a processed mesh with a camera and sun light",
                               inputs={"mesh": "mesh.glb", "size": "int"},
                               outputs={"png": "image.png"})]
    requirements = Requirements(min_memory_gb=2, disk_gb=1,
                                evidence="Blender's own minimums; a single off-screen render per version")

    def run(self, ctx: StageContext) -> StageOutput:
        out = ctx.work_dir / "preview.png"
        report = self._blend(ctx, "preview_thumbnail.py", {
            "input": str(ctx.inputs["mesh"]), "output": str(out),
            "size": int(ctx.params.get("size") or 512)})
        return StageOutput({"png": out}, kinds={"png": "image.png"},
                           metadata=report)


VIEWS = ("front", "right", "back", "left")


class BlenderViews(_Blender):
    order = 790
    id = "blender-views"
    name = "Blender views render"
    capabilities = [Capability("render.views", "Picture a model from its four sides",
                               inputs={"mesh": "mesh.glb", "size": "int"},
                               outputs={name: "image.png" for name in VIEWS}),
                    Capability("render.orbit", "Picture a model all the way round",
                               inputs={"mesh": "mesh.glb"}, outputs={"list": "image.list"})]
    requirements = Requirements(min_memory_gb=2, disk_gb=1,
                                evidence="Blender's own minimums; four off-screen renders")

    def _orbit(self, ctx: StageContext) -> StageOutput:
        from tools.core.imageops import lists

        count = int(ctx.params.get("frames") or 36)
        outputs = {str(360 * n / count): ctx.work_dir / f"{n:04d}.png" for n in range(count)}
        report = self._blend(ctx, "render_views.py", {
            "input": str(ctx.inputs["mesh"]), "outputs": {n: str(p) for n, p in outputs.items()},
            "size": int(ctx.params.get("size") or 512), "elevation": float(ctx.params.get("elevation") or 0),
            "lens": "perspective", "transparent": bool(ctx.params.get("transparent"))})
        made = lists._write([path.read_bytes() for path in outputs.values()], ctx.work_dir / "out")
        return StageOutput(made, kinds={"list": "image.list"}, metadata=report)

    def run(self, ctx: StageContext) -> StageOutput:
        if ctx.capability == "render.orbit":
            return self._orbit(ctx)
        outputs = {name: ctx.work_dir / f"{name}.png" for name in VIEWS}
        report = self._blend(ctx, "render_views.py", {
            "input": str(ctx.inputs["mesh"]), "outputs": {n: str(p) for n, p in outputs.items()},
            "size": int(ctx.params.get("size") or 512), "elevation": float(ctx.params.get("elevation") or 0),
            "lens": ctx.params.get("lens") or "perspective"})
        return StageOutput(outputs, kinds={name: "image.png" for name in VIEWS}, metadata=report)


class BlenderSpriteFrames(_Blender):
    order = 800
    id = "blender-sprite-frames"
    name = "Blender sprite frames"
    capabilities = [Capability("mesh.sprite-frames", "Picture a model's animation as sprite frames",
                               inputs={"mesh": "mesh.glb"}, outputs={"sheet": "image.png"})]
    requirements = Requirements(min_memory_gb=2, disk_gb=1, evidence="Blender's own minimums")

    def run(self, ctx: StageContext) -> StageOutput:
        report = self._blend(ctx, "sprite_frames.py", {
            "input": str(ctx.inputs["mesh"]), "out": str(ctx.work_dir), "clip": str(ctx.params.get("clip") or ""),
            "frames": int(ctx.params.get("frames") or 8), "view": ctx.params.get("view") or "right",
            "size": int(ctx.params.get("size") or 256), "elevation": float(ctx.params.get("elevation") or 0)})
        files = {"sheet": ctx.work_dir / "sheet.png",
                 **{f"frame_{n}": ctx.work_dir / f"frame_{n}.png" for n in range(1, report["frames"] + 1)}}
        return StageOutput(files, kinds={name: "image.png" for name in files}, metadata=report)


class BlenderLods(_Blender):
    order = 540
    id = "blender-lod"
    name = "Blender levels of detail"
    capabilities = [Capability("mesh.lod", "Make up to three lighter copies of a mesh for distance rendering",
                               inputs={"mesh": "mesh.glb", "levels": "int"},
                               outputs={"lod1": "mesh.glb", "report": "report.json"})]
    requirements = Requirements(min_memory_gb=2, disk_gb=1,
                                evidence="Blender's own minimums; memory grows with mesh size")

    def run(self, ctx: StageContext) -> StageOutput:
        levels = int(ctx.params.get("levels") or 2)
        outputs = {f"lod{n}": ctx.work_dir / f"lod{n}.glb" for n in range(1, levels + 1)}
        report = self._blend(ctx, "lod.py", {
            "input": str(ctx.inputs["mesh"]), "outputs": [str(p) for p in outputs.values()],
            "ratios": [0.5 ** n for n in range(1, levels + 1)],
            "bake": bool(ctx.params.get("bake")),
            "max_texture_px": int(ctx.params.get("max_texture_px") or 2048)})
        return StageOutput({**outputs, "report": ctx.work_dir / "blender-report.json"},
                           kinds={**{k: "mesh.glb" for k in outputs}, "report": "report.json"}, metadata=report)


class BlenderProps(_Blender):
    """A prop sheet: split the mesh, then give each prop the single-prop cleanup."""

    order = 550
    id = "blender-props"
    name = "Blender prop sheet split"
    capabilities = [Capability("mesh.split-props",
                               "Split one mesh holding several props into upright, cleaned props with levels of detail",
                               inputs={"mesh": "mesh.glb", "max_triangles": "int", "target_height_m": "float",
                                       "lods": "int", "max_texture_px": "int", "upright": "bool"},
                               outputs={"prop_01": "mesh.glb", "report": "report.json"})]
    requirements = Requirements(min_memory_gb=4, disk_gb=1,
                                evidence="Blender's own minimums; memory grows with mesh size")

    def run(self, ctx: StageContext) -> StageOutput:
        split_dir = ctx.work_dir / "split"
        split_dir.mkdir(parents=True, exist_ok=True)
        split = self._blend(ctx, "split_props.py", {"input": str(ctx.inputs["mesh"]), "out_dir": str(split_dir)})
        tallest = max(p["height"] for p in split["props"])
        target = ctx.params.get("target_height_m")
        artifacts, props = {}, []
        for prop in split["props"]:
            name = prop["name"]
            out = ctx.work_dir / f"{name}.glb"
            # The height asked for is the tallest prop's; the others keep their size beside it.
            height = float(target) * prop["height"] / tallest if target else None
            processed = self._blend(ctx, "process_mesh.py", {
                "input": str(split_dir / f"{name}.glb"), "output": str(out),
                "max_triangles": int(ctx.params.get("max_triangles") or 5000), "target_height_m": height,
                "join": True, "make_uvs": True, "max_texture_px": int(ctx.params.get("max_texture_px") or 2048),
                "cleanup": ctx.params.get("cleanup") or "auto",
                "upright": bool(ctx.params.get("upright", True)), "square_up": True,
                "texture_format": ctx.params.get("texture_format") or "keep"})
            artifacts[name] = out
            levels = int(ctx.params.get("lods") or 0)
            if levels:
                lods = [ctx.work_dir / f"{name}_lod{n}.glb" for n in range(1, levels + 1)]
                self._blend(ctx, "lod.py", {
                    "input": str(out), "outputs": [str(p) for p in lods],
                    "ratios": [0.5 ** n for n in range(1, levels + 1)], "bake": bool(ctx.params.get("lod_bake")),
                    "max_texture_px": int(ctx.params.get("max_texture_px") or 2048)})
                artifacts.update({p.stem: p for p in lods})
            props.append({"name": name, "height_m": height, "triangles": processed["after"]["triangles"],
                          "processing": processed})
        if ctx.params.get("web_copy"):
            from tools.core.providers.gltfpack import Gltfpack, compress
            packer = Gltfpack().detect()
            if not packer.installed:
                raise RuntimeError("; ".join(packer.missing))
            copies = compress(packer.location, artifacts, ctx)[0]
            artifacts.update({f"web_{k}": v for k, v in copies.items()})
        report = ctx.work_dir / "props.json"
        report.write_text(json.dumps({"loose_parts": split["loose_parts"], "props": props}, indent=2))
        return StageOutput({**artifacts, "report": report},
                           kinds={**{k: "mesh.glb" for k in artifacts}, "report": "report.json"},
                           metadata={"props": len(props)})


class BlenderRepaint(_Blender):
    """A skin: bake a repainted copy of the same shape onto a model's own UVs."""

    order = 710
    id = "blender-repaint"
    name = "Blender skin bake"
    capabilities = [Capability("mesh.bake-paint", "Give a finished model the paint of a repainted copy of its shape",
                               inputs={"mesh": "mesh.glb", "paint": "mesh.glb", "report": "report.json"},
                               outputs={"mesh": "mesh.glb", "report": "report.json"})]
    requirements = Requirements(min_memory_gb=4, disk_gb=1,
                                evidence="Blender's own minimums; memory grows with mesh size")

    def run(self, ctx: StageContext) -> StageOutput:
        report = json.loads(Path(ctx.inputs["report"]).read_text(encoding="utf-8"))
        if not report.get("placement"):
            raise RuntimeError("this version does not record where its mesh was placed; make it again")
        wanted = {}
        for role, info in glb.painted_textures(ctx.inputs["mesh"]).items():
            form = {"image/png": "PNG", "image/jpeg": "JPEG", "image/webp": "WEBP"}.get(info["mime"])
            if not form:
                raise RuntimeError(f"cannot write a {info['mime']} texture")
            wanted[role] = {"path": str(ctx.work_dir / f"{role}.{form.lower()}"), "format": form,
                            "width": info["width"] or 2048, "height": info["height"] or 2048}
        baked = self._blend(ctx, "bake_paint.py", {
            "target": str(ctx.inputs["mesh"]), "source": str(ctx.inputs["paint"]),
            "placement": report["placement"], "images": wanted})
        out = ctx.work_dir / "skinned.glb"
        glb.repaint(ctx.inputs["mesh"], out, {role: w["path"] for role, w in wanted.items()})
        report.setdefault("actions", []).append("new skin: " + ", ".join(sorted(wanted)) + " baked from a repaint")
        kept = ctx.work_dir / "process.json"
        kept.write_text(json.dumps(report, indent=2), encoding="utf-8")
        textures = {role: Path(w["path"]) for role, w in wanted.items()}
        return StageOutput({"mesh": out, "report": kept, **textures},
                           kinds={"mesh": "mesh.glb", "report": "report.json",
                                  **{r: f"image.{p.suffix[1:]}" for r, p in textures.items()}},
                           metadata={"missed": baked.get("missed")})


class BlenderProcessor(_Blender):
    order = 140
    id = "blender-process"
    name = "Blender mesh processing"
    capabilities = [Capability("mesh.process",
                               "Apply transforms, join, merge by distance, consistent normals, reduce to a budget "
                               "(rebuild and re-bake broken heavy meshes), "
                               "UVs if missing, scale to a height, origin at the base",
                               inputs={"mesh": "mesh.glb", "max_triangles": "int", "target_height_m": "float",
                                       "join": "bool", "make_uvs": "bool", "max_texture_px": "int",
                                       "upright": "bool"},
                               outputs={"mesh": "mesh.glb", "report": "report.json"})]
    requirements = Requirements(min_memory_gb=2, disk_gb=1,
                                evidence="Blender's own minimums; memory grows with mesh size")

    def run(self, ctx: StageContext) -> StageOutput:
        out = ctx.work_dir / "processed.glb"
        params = ctx.params
        report = self._blend(ctx, "process_mesh.py", {
            "input": str(ctx.inputs["mesh"]), "output": str(out),
            "max_triangles": int(params["max_triangles"]) if params.get("max_triangles") else None,
            "target_height_m": float(params["target_height_m"]) if params.get("target_height_m") else None,
            "join": bool(params.get("join", True)), "make_uvs": bool(params.get("make_uvs", True)),
            "max_texture_px": int(params.get("max_texture_px") or 2048),
            "upright": bool(params.get("upright")), "cleanup": params.get("cleanup") or "auto",
            "texture_format": params.get("texture_format") or "keep"})
        return StageOutput({"mesh": out, "report": ctx.work_dir / "blender-report.json"},
                           kinds={"mesh": "mesh.glb", "report": "report.json"}, metadata=report)


def script_error(log: str) -> str:
    """The last Python error line in Blender's output, without its colour codes."""
    lines = re.sub(r"\x1b\[[0-9;]*m", "", log).splitlines()
    found = [ln.strip() for ln in lines if re.match(r"\s*[\w.]*(Error|Exception|Exit)\b.*:", ln)
             and not ln.startswith("Error: script failed")]
    return found[-1][:500] if found else ""


class BlenderScript(_Blender):
    """An agent's change script (ADR 0008). The stage that uses it waits for a person first."""

    order = 740
    id = "blender-script"
    name = "Blender change script"
    # Usually written by an agent: counted as AI for the disclosure, which errs towards saying so.
    generative_ai = True
    capabilities = [Capability("mesh.script", "Change a model with a Blender script a person approved",
                               inputs={"mesh": "mesh.glb (none to build a new model)", "script": "text"},
                               outputs={"mesh": "mesh.glb", "report": "report.json"})]
    requirements = Requirements(min_memory_gb=2, disk_gb=1,
                                evidence="Blender's own minimums; what the script does decides the rest")

    def run(self, ctx: StageContext) -> StageOutput:
        out = ctx.work_dir / "changed.glb"
        textures, licences = {}, []
        for wanted in str(ctx.params.get("textures") or "").split(","):
            if not wanted.strip():
                continue
            # After the approval: the person saw what would be downloaded.
            name, _, resolution = wanted.strip().partition(":")
            got = polyhaven.fetch(name, resolution or "1k", ctx.work_dir / "textures")
            textures[name] = {k: str(v) for k, v in got["paths"].items()}
            licences.append(LicenceRecord(f"Poly Haven {name}", "commercial-clear", output_terms="CC0-1.0",
                                          source_url=got["source_url"]))
        try:
            report = self._blend(ctx, "apply_change.py", {
                "input": str(ctx.inputs["mesh"]) if "mesh" in ctx.inputs else None, "script": str(ctx.inputs["script"]), "output": str(out),
                "textures": textures})
        except procs.ProcessFailed as e:
            # The script's own error is what whoever wrote it needs, not Blender's exit code.
            why = script_error(e.tail)
            raise RuntimeError(f"the script failed: {why}" if why else str(e)) from None
        finally:
            (ctx.work_dir / "live.glb").unlink(missing_ok=True)   # only for watching the run
        if "mesh" in ctx.inputs:
            lost = finishes.carry_over(ctx.inputs["mesh"], out)
            if lost:
                report = {**report, "finishes": lost}
                write_json(ctx.work_dir / "blender-report.json", report)
        return StageOutput({"mesh": out, "report": ctx.work_dir / "blender-report.json"},
                           kinds={"mesh": "mesh.glb", "report": "report.json"}, metadata=report, licences=licences)


class BlenderBuild(_Blender):
    """One build script as a workflow step (ADR 0011). The stage that uses it waits for a person:
    the script may have been edited since it last ran."""

    order = 750
    id = "blender-build"
    name = "Blender build script"
    generative_ai = True
    capabilities = [Capability("mesh.build", "Run a build script in a background Blender",
                               inputs={"scene": "blend of the step before", "mesh": "mesh.glb to start from",
                                       "script": "text"},
                               outputs={"scene": "blend", "mesh": "mesh.glb", "report": "report.json"})]
    requirements = Requirements(min_memory_gb=2, disk_gb=1,
                                evidence="Blender's own minimums; what the script does decides the rest")

    def run(self, ctx: StageContext) -> StageOutput:
        from tools.core import build_scripts      # it imports this module

        script, report = ctx.work_dir / "build.py", ctx.work_dir / "report.json"
        scene, out = ctx.work_dir / "scene.blend", ctx.work_dir / "mesh.glb"
        script.write_text(str(ctx.params["script"]), encoding="utf-8")
        args = {"script": str(script), "blend": str(scene), "glb": str(out), "report": str(report),
                "source": str(ctx.inputs["scene"]) if "scene" in ctx.inputs else None,
                "model": str(ctx.inputs["mesh"]) if "mesh" in ctx.inputs else None}
        # <library>/<asset>/<version>/stages/<stage>: the script may read the library, as when it first ran.
        command, env = build_scripts.blender(blender_exe(), args, ctx.work_dir.parents[3], ctx.work_dir)
        try:
            procs.run(command, ctx.log, cwd=ctx.work_dir, env=env, timeout_s=ctx.timeout_s,
                      cancelled=ctx.cancelled)
        except procs.ProcessFailed as e:
            why = script_error(e.tail)
            raise RuntimeError(f"the script failed: {why}" if why else str(e)) from None
        made = {"scene": scene, "report": report, **({"mesh": out} if out.is_file() else {})}
        return StageOutput(made, kinds={"scene": "blend", "mesh": "mesh.glb", "report": "report.json"},
                           # A script can read any file of the project: nothing says whose they are.
                           licences=[LicenceRecord("Built by a script", "unknown")])


def script_in(reply: str) -> str:
    """The script of a reply: its first fenced block, or the whole of it."""
    found = re.search(r"```(?:python|py)?[ \t]*\n(.*?)```", reply, re.S)
    return (found.group(1) if found else reply).strip()


class BlenderWired(_Blender):
    """A script that comes down a wire, so that nobody has read it. It runs only where Apollo can
    sandbox it (ADR 0011): no network, and it writes only into its own stage folder."""

    order = 480
    id = "blender-wired"
    name = "Blender wired script"
    generative_ai = True
    capabilities = [Capability("mesh.run-script", "Run a script given by a wire, sandboxed (macOS)",
                               inputs={"code": "text", "mesh": "mesh.glb to start from"},
                               outputs={"scene": "blend", "mesh": "mesh.glb", "report": "report.json"})]
    requirements = Requirements(os=("macos",), min_memory_gb=2, disk_gb=1,
                                evidence="Blender's own minimums; what the script does decides the rest")

    def run(self, ctx: StageContext) -> StageOutput:
        from tools.core import build_scripts      # it imports this module

        code = script_in(ctx.inputs["code"].read_text(encoding="utf-8"))
        if not code or len(code) > build_scripts.LIMIT:
            raise RuntimeError(f"give a script, under {build_scripts.LIMIT} characters")
        script, report = ctx.work_dir / "build.py", ctx.work_dir / "report.json"
        scene, out = ctx.work_dir / "scene.blend", ctx.work_dir / "mesh.glb"
        script.write_text(code, encoding="utf-8")
        args = {"script": str(script), "blend": str(scene), "glb": str(out), "report": str(report),
                "source": None, "model": str(ctx.inputs["mesh"]) if "mesh" in ctx.inputs else None}
        command, env = build_scripts.blender(blender_exe(), args, ctx.work_dir.parents[3], ctx.work_dir)
        if env is None:
            raise RuntimeError("a wired script runs only in Apollo's sandbox, which is macOS only and must "
                               "not be turned off. Use the Build script node, which asks you first")
        try:
            procs.run(command, ctx.log, cwd=ctx.work_dir, env=env, timeout_s=ctx.timeout_s,
                      cancelled=ctx.cancelled)
        except procs.ProcessFailed as e:
            why = script_error(e.tail)
            raise RuntimeError(f"the script failed: {why}" if why else str(e)) from None
        if not out.is_file():
            raise RuntimeError("the script left no model")
        return StageOutput({"scene": scene, "mesh": out, "report": report},
                           kinds={"scene": "blend", "mesh": "mesh.glb", "report": "report.json"},
                           licences=[LicenceRecord("Built by a script", "unknown")])


PROVIDERS = (BlenderProcedural, BlenderThumbnail, BlenderProcessor, BlenderWired, BlenderLods, BlenderProps, BlenderRepaint, BlenderScript, BlenderBuild, BlenderViews, BlenderSpriteFrames)
