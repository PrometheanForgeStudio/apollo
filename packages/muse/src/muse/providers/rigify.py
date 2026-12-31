"""Blender Rigify: rigs a character mesh with a skeleton and skin weights.

Runs `blender -b --factory-startup --python rigify_character.py -- '<json>'`: no user add-ons or
startup scripts, only Apollo's own script in tools/core/blender_scripts/.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from hephaestus import locate, procs
from hephaestus.licensing import LicenceRecord
from hephaestus.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput

SCRIPTS = Path(__file__).resolve().parents[1] / "blender_scripts"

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


class BlenderRigify(Provider):
    order = 220
    id = "blender-rigify"
    name = "Blender Rigify character rig"
    kind = "blender"
    homepage = "https://www.blender.org/"
    capabilities = [Capability("mesh.rig",
                               "Rig a character mesh with Blender Rigify: build a metarig, generate a "
                               "skeleton, bind the mesh with automatic weights, export a rigged GLB",
                               inputs={"mesh": "mesh.glb", "target_height_m": "float", "skin": "bool",
                                       "bones": "list[str]"},
                               outputs={"mesh": "mesh.glb", "report": "report.json"})]
    requirements = Requirements(min_memory_gb=2, disk_gb=1,
                                evidence="Blender's own minimums; rigify runs on CPU")
    licences = [BLENDER_LICENCE]
    # Rigify is deterministic tooling: its output belongs to the user, not generative AI.
    generative_ai = False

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
        return ProviderStatus(True, version, exe, message=f"Blender {version} (rigify built in)")

    def run(self, ctx: StageContext) -> StageOutput:
        status = self.detect()
        if not status.installed:
            raise RuntimeError("; ".join(status.missing))
        report = ctx.work_dir / "blender-report.json"
        out = ctx.work_dir / "rigged.glb"
        args = {
            "input": str(ctx.inputs["mesh"]),
            "output": str(out),
            "report": str(report),
            "target_height_m": float(ctx.params["target_height_m"]) if ctx.params.get("target_height_m") else None,
            "skin": bool(ctx.params.get("skin", True)),
            "bones": ctx.params.get("bones"),
        }
        procs.run([status.location, "-b", "--factory-startup", "--python-exit-code", "1",
                   "--python", SCRIPTS / "rigify_character.py", "--", json.dumps(args)],
                  ctx.log, cwd=ctx.work_dir, timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        if not report.exists():
            raise RuntimeError("Blender ran rigify_character.py but wrote no report; see the log")
        data = json.loads(report.read_text())
        return StageOutput({"mesh": out, "report": report},
                           kinds={"mesh": "mesh.glb", "report": "report.json"}, metadata=data)


__all__ = ["BlenderRigify"]


PROVIDERS = (BlenderRigify,)
