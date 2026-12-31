"""Unreal Engine import check: headless editor Python validates an imported mesh.

Designed for roadmap D6. Unreal is never downloaded from here. The engine is the one the Epic
Games Launcher installed, or `APOLLO_UNREAL`. The check runs `unreal_check.py` in the editor's
own Python, in an empty project made for it.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from hephaestus import locate, procs
from hephaestus.licensing import LicenceRecord
from hephaestus.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput


EPIC = {"darwin": ("/Users/Shared/Epic Games",), "win32": (r"C:\Program Files\Epic Games",)}
"""Where the Epic Games Launcher puts engines."""


def engines() -> list[tuple[str, Path]]:
    """Installed engines, newest first, as (version like "5.9", folder)."""
    found = []
    for root in EPIC.get(sys.platform, ()):
        for folder in Path(root).glob("UE_*"):
            try:
                v = json.loads((folder / "Engine" / "Build" / "Build.version").read_text("utf-8"))
                found.append(((v["MajorVersion"], v["MinorVersion"]), folder))
            except (OSError, ValueError, KeyError):
                continue
    return [(f"{major}.{minor}", folder) for (major, minor), folder in sorted(found, reverse=True)]


def editor(version: str | None = None, commandlet: bool = True) -> str | None:
    """The editor program: of the engine with that version, or else of the newest one.
    `commandlet` picks the one without a window."""
    named = locate.find("UnrealEditor", env_var="APOLLO_UNREAL",
                        aliases=("UE4Editor", "UnrealEditor.exe", "UE4Editor.exe"))
    if named or os.environ.get("APOLLO_UNREAL"):
        return named
    installed = engines()
    for _, folder in sorted(installed, key=lambda e: e[0] != version):
        binaries = folder / "Engine" / "Binaries"
        name = "UnrealEditor-Cmd" if commandlet else "UnrealEditor"
        for path in (binaries / "Mac" / name, binaries / "Win64" / f"{name}.exe", binaries / "Linux" / name):
            if path.is_file():
                return str(path)
    return None


CHECK = Path(__file__).parents[1] / "unreal_check.py"


class UnrealImport(Provider):
    order = 510
    id = "unreal-import"
    name = "Unreal Engine import check"
    homepage = "https://www.unrealengine.com/"
    kind = "engine"
    generative_ai = False
    capabilities = [Capability(
        "engine.import-check.unreal",
        "Import a mesh into Unreal (headless editor Python) and report import results",
        inputs={"mesh": "mesh.glb"}, outputs={"report": "report.json"})]
    requirements = Requirements(
        os=("macos", "windows", "linux"), accelerators=("cpu",),
        min_memory_gb=16, recommended_memory_gb=32, disk_gb=50, network=False,
        evidence="Unreal Engine editor import check; memory numbers are the editor's own minimums")
    install_hint = ("Install Unreal Engine yourself (Epic Games Launcher; EULA governs use; Apollo never downloads it), "
                    "then set APOLLO_UNREAL to the editor binary")
    licences = [
        LicenceRecord("Unreal Engine", "not-applicable", code_licence="proprietary",
                      source_url="https://www.unrealengine.com/", verified_on="2026-12-19",
                      notes="EULA governs use; Apollo does not distribute Unreal"),
    ]

    def install(self, log) -> ProviderStatus:
        """Unreal Engine is installed by the operator; Apollo never downloads it."""
        Path(log).write_text("Unreal Engine is not installed by Apollo. Install it yourself: "
                           + self.install_hint + "\n")
        raise RuntimeError("cannot install Unreal Engine from Apollo: " + self.install_hint)

    def detect(self) -> ProviderStatus:
        missing = [] if editor() else ["Unreal Editor not found (set APOLLO_UNREAL)"]
        return ProviderStatus(not missing, missing=missing,
                              message="Unreal ready" if not missing else "Unreal not installed")

    def run(self, ctx: StageContext) -> StageOutput:
        exe = editor()
        if not exe:
            raise RuntimeError("Unreal Editor not found (set APOLLO_UNREAL)")
        project = ctx.work_dir / "unreal-check" / "ApolloCheck.uproject"
        project.parent.mkdir(parents=True, exist_ok=True)
        project.write_text(json.dumps({
            "FileVersion": 3,
            "Plugins": [{"Name": "PythonScriptPlugin", "Enabled": True}],
        }), "utf-8")
        out = ctx.work_dir / "unreal_report.json"
        script = project.parent / "check.py"
        paths = f"MESH = {str(ctx.inputs['mesh'])!r}\nREPORT = {str(out)!r}\n"
        script.write_text(paths + CHECK.read_text("utf-8"), "utf-8")
        procs.run([exe, project, "-run=pythonscript", f"-script={script}", "-unattended", "-nop4",
                   "-nosplash", "-nullrhi", "-stdout"],
                  ctx.log, cwd=ctx.work_dir, timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        if not out.exists():
            raise RuntimeError("Unreal import check wrote no report; see the log")
        return StageOutput({"report": out}, kinds={"report": "report.json"})


__all__ = ["UnrealImport", "editor", "engines"]


PROVIDERS = (UnrealImport,)
