"""Unity import check: headless Unity batch mode validates an imported GLB.

Designed for parity with Unreal/Godot. Unity is never downloaded or launched
from here: the provider reports `not-installed` until the operator sets
`APOLLO_UNITY` (or `Unity`/`Unity.exe` is on PATH). Import checks run through
Unity's own batch mode with an editor script the operator supplies.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from hephaestus import locate, procs
from hephaestus.licensing import LicenceRecord
from hephaestus.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput


def _unity() -> str | None:
    return locate.find("Unity", env_var="APOLLO_UNITY",
                       aliases=("Unity.exe", "unity"))


HUB = {"darwin": ("/Applications/Unity/Hub/Editor", "Unity.app/Contents/MacOS/Unity"),
       "win32": (r"C:\Program Files\Unity\Hub\Editor", "Editor/Unity.exe"),
       "linux": ("/opt/Unity/Hub/Editor", "Editor/Unity")}
"""Where Unity Hub puts editors, from the examples in Unity's command-line reference."""


def editor(version: str | None = None) -> str | None:
    """The editor program: of the version the project names, or else any installed one."""
    named = _unity()
    if named or os.environ.get("APOLLO_UNITY") or sys.platform not in HUB:
        return named
    root, program = HUB[sys.platform]
    found = sorted(Path(root).glob("*"), key=lambda f: (f.name == version, f.name), reverse=True)
    return next((str(f / program) for f in found if (f / program).is_file()), None)


class UnityImport(Provider):
    order = 520
    id = "unity-import"
    name = "Unity import check"
    homepage = "https://unity.com/"
    kind = "engine"
    generative_ai = False
    capabilities = [Capability(
        "engine.import-check.unity",
        "Import a mesh into Unity (headless batch mode) and report import results",
        inputs={"mesh": "mesh.glb"}, outputs={"report": "report.json"})]
    requirements = Requirements(
        os=("macos", "windows", "linux"), accelerators=("cpu",),
        min_memory_gb=8, recommended_memory_gb=16, disk_gb=30, network=False,
        evidence="Unity Editor import check; memory numbers are the editor's own minimums")
    install_hint = ("Install Unity Editor yourself (Unity Hub; Unity Personal EULA governs use; "
                    "Apollo never downloads it), then set APOLLO_UNITY to the editor binary")
    licences = [
        LicenceRecord("Unity Editor", "not-applicable", code_licence="proprietary",
                      source_url="https://unity.com/", verified_on="2026-12-21",
                      notes="EULA governs use; Apollo does not distribute Unity"),
    ]

    def install(self, log) -> ProviderStatus:
        """Unity Editor is installed by the operator; Apollo never downloads it."""
        Path(log).write_text("Unity Editor is not installed by Apollo. Install it yourself: "
                             + self.install_hint + "\n")
        raise RuntimeError("cannot install Unity Editor from Apollo: " + self.install_hint)

    def detect(self) -> ProviderStatus:
        missing: list[str] = []
        exe = _unity()
        if not exe:
            missing.append("Unity Editor not found on PATH (set APOLLO_UNITY)")
        return ProviderStatus(not missing, missing=missing,
                              message="Unity ready" if not missing else "Unity not installed")

    def run(self, ctx: StageContext) -> StageOutput:
        status = self.detect()
        if not status.installed:
            raise RuntimeError("; ".join(status.missing))
        exe = _unity()
        mesh = ctx.inputs["mesh"]
        out = ctx.work_dir / "unity_report.json"
        procs.run([exe, "-batchmode", "-quit", "-nographics",
                   "-projectPath", str(ctx.work_dir),
                   "-executeMethod", "ApolloUnityCheck.Run",
                   "-mesh", str(mesh), "-out", str(out)],
                  ctx.log, cwd=ctx.work_dir, timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        if not out.exists():
            raise RuntimeError("Unity import check wrote no report; see the log")
        return StageOutput({"report": out}, kinds={"report": "report.json"})


__all__ = ["UnityImport"]


PROVIDERS = (UnityImport,)
