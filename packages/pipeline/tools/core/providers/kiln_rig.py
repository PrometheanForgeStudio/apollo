"""Learned auto-rigging and preset motions, through blender-kiln's tools.

`autorig.py` runs SkinTokens (VAST-AI) and renames its bones; `presets.py` plays motion clips on
that rig. Both are blender-kiln's (MIT; its retargeting and clips come from image-to-3dlab,
Apache-2.0). Apollo only calls them, and never installs or downloads anything.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

from tools.core import glb, procs
from tools.core.licensing import LicenceRecord
from tools.core.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput
from tools.core.providers.blender import blender_exe
from tools.lib.ai_defaults import kiln_tools


def _tool(name: str) -> Path:
    path = kiln_tools() / name
    if not path.is_file():
        raise RuntimeError(f"blender-kiln has no {name}: update the plugin, or set APOLLO_KILN_DIR")
    return path


def _env() -> dict:
    env = os.environ.copy()
    exe = blender_exe()
    if exe:
        env["BLENDER"] = exe
    return env


class _KilnProvider(Provider):
    kind = "python-worker"
    homepage = "https://github.com/instruktlabs/kiln"
    generative_ai = True
    script = ""

    def detect(self) -> ProviderStatus:
        missing = []
        try:
            location = str(_tool(self.script))
        except RuntimeError as e:
            location, missing = None, [str(e)]
        if not blender_exe():
            missing.append("Blender not found (set APOLLO_BLENDER)")
        return ProviderStatus(not missing, location=location, missing=missing,
                              message="" if missing else f"blender-kiln {self.script} ready")


class SkinTokensRig(_KilnProvider):
    id = "skintokens"
    name = "SkinTokens auto-rig"
    script = "autorig.py"
    install_hint = ("Install the blender-kiln plugin, then `python3 <plugin>/tools/autorig.py setup --yes` "
                    "(about 5.6 GB)")
    capabilities = [Capability("mesh.rig", "Fit a skeleton and skin weights to a humanoid in a T or A pose, "
                                           "or to a standing four-legged animal",
                               inputs={"mesh": "mesh.glb"}, outputs={"mesh": "mesh.glb", "report": "report.json"})]
    requirements = Requirements(min_memory_gb=16, recommended_memory_gb=16, disk_gb=6,
                                accelerators=("metal", "cuda", "rocm"),
                                evidence="blender-kiln's measurement: about 7 GB and 35-54 s per mesh on Apple M-series")
    licences = [LicenceRecord("SkinTokens code and checkpoints (VAST-AI)", "conditional", code_licence="MIT",
                              weights_licence="MIT", source_url="https://huggingface.co/VAST-AI/SkinTokens",
                              conditions=["Keep the SkinTokens MIT notice with anything that redistributes it"],
                              verified_on="2026-12-25",
                              notes="Trained on ArticulationXL 2.0, VRoid Hub and ModelsResource (model card); "
                                    "the card states no licence for that data. ModelsResource hosts models "
                                    "taken from existing games")]

    def detect(self) -> ProviderStatus:
        status = super().detect()
        if status.installed:
            import subprocess
            check = subprocess.run([sys.executable, status.location, "status", "--quick"],
                                   capture_output=True, text=True, timeout=60)
            if check.returncode:
                return ProviderStatus(False, location=status.location,
                                      missing=["SkinTokens is not set up: " + self.install_hint])
        return status

    def run(self, ctx: StageContext) -> StageOutput:
        status = self.detect()
        if not status.installed:
            raise RuntimeError("; ".join(status.missing))
        source = ctx.work_dir / "character.glb"
        shutil.copy2(ctx.inputs["mesh"], source)
        out_dir = ctx.work_dir / "rig"
        body = ctx.params.get("body") or "humanoid"
        try:
            procs.run([sys.executable, status.location, "rig", "--asset", source, "--out", out_dir,
                       "--body", body], ctx.log, cwd=ctx.work_dir, env=_env(), timeout_s=ctx.timeout_s,
                      cancelled=ctx.cancelled)
        except procs.ProcessFailed as e:
            # The rigger says what is wrong with the model: pass that on, not only the exit code.
            why = [l for l in ctx.log.read_text(errors="replace").splitlines() if l.startswith("autorig: FAIL")]
            raise RuntimeError(why[-1].removeprefix("autorig: FAIL: ") if why else str(e)) from e
        rigged = out_dir / "character_rigged.glb"
        if not rigged.is_file():
            pose = "standing on four legs, head forward" if body == "quadruped" else "in a T or A pose"
            raise RuntimeError(f"the auto-rigger wrote no rigged GLB; see the log (is the model {pose}?)")
        report = ctx.work_dir / "rig.json"
        lines = [l for l in ctx.log.read_text(errors="replace").splitlines() if l.startswith("autorig: {")]
        data = json.loads(lines[-1].split("autorig: ", 1)[1]) if lines else {}
        report.write_text(json.dumps({"rig": data}, indent=2))
        return StageOutput({"mesh": rigged, "report": report},
                           kinds={"mesh": "mesh.glb", "report": "report.json"},
                           metadata={"rigger": "skintokens"}, model="SkinTokens")


class KilnMotions(_KilnProvider):
    id = "kiln-motions"
    name = "Preset motions (walk, run, jump, dance, ...)"
    script = "presets.py"
    install_hint = "Install the blender-kiln plugin"
    capabilities = [Capability("mesh.animate", "Play preset motion clips on a rig with blender-kiln's bone names",
                               inputs={"mesh": "mesh.glb", "motions": "text"},
                               outputs={"mesh": "mesh.glb", "report": "report.json"})]
    requirements = Requirements(min_memory_gb=4, disk_gb=1, evidence="Blender's own minimums")
    licences = [LicenceRecord(
        "Motion clips made with NVIDIA Kimodo-SOMA-RP-v1.1", "conditional",
        weights_licence="NVIDIA Open Model License", output_terms="NVIDIA claims no ownership of outputs",
        source_url="https://www.nvidia.com/en-us/agreements/enterprise-software/nvidia-open-model-license/",
        verified_on="2026-12-25",
        conditions=["Include the notice 'Licensed by NVIDIA Corporation under the NVIDIA Open Model License'"],
        notes="Read as a summary of the page; ask counsel before release")]

    def run(self, ctx: StageContext) -> StageOutput:
        status = self.detect()
        if not status.installed:
            raise RuntimeError("; ".join(status.missing))
        motions = [m.strip() for m in str(ctx.params.get("motions") or "").split(",") if m.strip()]
        if not motions:
            raise ValueError("name at least one motion, e.g. idle,walk,run")
        source = ctx.work_dir / "character.glb"
        shutil.copy2(ctx.inputs["mesh"], source)
        out_dir = ctx.work_dir / "anim"
        procs.run([sys.executable, status.location, "animate", "--asset", source, "--motion", ",".join(motions),
                   "--loop", "--out", out_dir],
                  ctx.log, cwd=ctx.work_dir, env=_env(), timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        animated = out_dir / "character_animated.glb"
        if not animated.is_file():
            raise RuntimeError("no animated GLB was written; see the log")
        # Godot reads a `_loop` suffix as "this clip loops" and drops it, so the one-off take beside
        # it needs a name of its own or the two collide.
        clips = [a.get("name") for a in glb.read(animated).animations]
        once = {name: f"{name}_full" for name in clips if f"{name}_loop" in clips}
        if once:
            glb.rename_nodes(animated, animated, once, kind="animations")
        report = out_dir / "character_animated.measures.json"
        artifacts = {"mesh": animated}
        kinds = {"mesh": "mesh.glb"}
        if report.is_file():
            artifacts["report"], kinds["report"] = report, "report.json"
        return StageOutput(artifacts, kinds=kinds, metadata={"motions": motions}, model="Kimodo-SOMA-RP-v1.1")


class KilnGaits(_KilnProvider):
    id = "kiln-quadruped"
    name = "Four-legged walk and idle"
    script = "quadruped.py"
    install_hint = "Install the blender-kiln plugin"
    generative_ai = False
    CLIPS = ("idle", "walk")
    capabilities = [Capability("mesh.animate.quadruped", "Scripted walk and idle cycles on a four-legged rig",
                               inputs={"mesh": "mesh.glb", "motions": "text"},
                               outputs={"mesh": "mesh.glb", "report": "report.json"})]
    requirements = Requirements(min_memory_gb=4, disk_gb=1, evidence="Blender's own minimums")
    licences = [LicenceRecord("blender-kiln quadruped.py (scripted cycles)", "not-applicable", code_licence="MIT",
                              source_url="https://github.com/instruktlabs/kiln", verified_on="2026-12-25")]

    def run(self, ctx: StageContext) -> StageOutput:
        status = self.detect()
        if not status.installed:
            raise RuntimeError("; ".join(status.missing))
        motions = [m.strip() for m in str(ctx.params.get("motions") or "").split(",") if m.strip()]
        if not motions or set(motions) - set(self.CLIPS):
            raise ValueError(f"a four-legged rig has these motions: {', '.join(self.CLIPS)}")
        source = ctx.work_dir / "character.glb"
        shutil.copy2(ctx.inputs["mesh"], source)
        out_dir = ctx.work_dir / "anim"
        animated = out_dir / "character_animated.glb"
        report = out_dir / "quadruped-report.json"
        try:
            procs.run([blender_exe(), "--background", "--factory-startup", "--python-exit-code", "1",
                       "--python", status.location, "--", "--asset", source, "--out", out_dir,
                       "--motions", ",".join(motions)],
                      ctx.log, cwd=ctx.work_dir, timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        except procs.ProcessFailed as e:
            if not report.is_file():      # it exits 1 too when a cycle it wrote fails its own check
                lines = [l for l in ctx.log.read_text(errors="replace").splitlines() if l.startswith("quadruped:")]
                raise RuntimeError(lines[-1] if lines else str(e)) from e
        if not animated.is_file() or not report.is_file():
            raise RuntimeError("no animated GLB was written; see the log")
        data = json.loads(report.read_text(encoding="utf-8"))
        bent = [name for name, m in data.items() if not m.get("ok")]
        if bent:
            raise RuntimeError(f"the legs lock straight in: {', '.join(bent)}; see the report in the log")
        # Godot loops a clip whose name ends in _loop and drops the suffix.
        glb.rename_nodes(animated, animated, {m: f"{m}_loop" for m in motions}, kind="animations")
        return StageOutput({"mesh": animated, "report": report},
                           kinds={"mesh": "mesh.glb", "report": "report.json"},
                           metadata={"motions": motions,
                                     "walk_speed_m_s": data.get("walk", {}).get("root_speed_m_s")})


__all__ = ["SkinTokensRig", "KilnMotions", "KilnGaits"]
