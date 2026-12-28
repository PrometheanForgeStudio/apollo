"""An agent's build scripts, kept with the model they make and run in a background Blender.

    <library>/<asset-id>/scripts/001-seat.py   one step each, never edited; a failed one ends .failed.py
    <library>/<asset-id>/scripts/work.blend    the model as the scripts left it
    <library>/<asset-id>/scripts/look/         pictures of it after the last run

No person approves these (docs/DECISIONS/0011). On macOS the script runs sandboxed (sandbox.py): no
network, it reads the library and the project folder, and it writes only in the asset's scripts folder
and the project's apollo/incoming/. Elsewhere it has the person's rights.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from tools.core import outputs, procs, sandbox
from tools.core.assets import Library
from tools.core.providers.blender import blender_exe, script_error
from tools.core.storage import FileLock, read_json

RUNNER = Path(__file__).parent / "blender_scripts" / "run_build.py"
LIMIT = 200_000
TIMEOUT = 1800
HEADER = """\
# Build script of the Apollo asset {asset_id}, run by Apollo in a background Blender.
# Starts from: {start}
import bmesh
import bpy
import common
import mathutils

"""


def _next(folder: Path) -> int:
    return max((int(p.name[:3]) for p in folder.glob("[0-9][0-9][0-9]-*.py")), default=0) + 1


def run(library: Library, asset_id: str, name: str, code: str, start: str = "", look: bool = True) -> dict:
    """Save `code` as the asset's next script and run it. `start`: "" goes on from the last run,
    "new" from an empty scene, a version like v0002 from that version's model."""
    library.get(asset_id)
    if not code.strip() or len(code) > LIMIT:
        raise ValueError(f"give the script, under {LIMIT} characters")
    model = None if start in ("", "new") else outputs.model_of(library, asset_id, start)[1]
    exe = blender_exe()
    if not exe:
        raise ValueError("Blender not found (install Blender 4.2+ or set APOLLO_BLENDER)")
    folder = library.asset_dir(asset_id) / "scripts"
    folder.mkdir(exist_ok=True)
    with FileLock(folder / ".lock"):      # two runs would write over each other's work
        blend = folder / "work.blend"
        source = blend if not start and blend.is_file() else None
        said = start if model else "the previous script" if source else "an empty scene"
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:50] or "script"
        path = folder / f"{_next(folder):03d}-{slug}.py"
        path.write_text(HEADER.format(asset_id=asset_id, start=said) + code.rstrip() + "\n", encoding="utf-8")
        shots = folder / "look"
        shots.mkdir(exist_ok=True)
        report_file, glb, log = folder / "report.json", shots / "work.glb", folder / "blender.log"
        report_file.unlink(missing_ok=True)
        glb.unlink(missing_ok=True)      # an emptied scene must not show the last model
        log.unlink(missing_ok=True)
        args = {"script": str(path), "blend": str(blend), "source": str(source) if source else None,
                "model": str(model) if model else None, "glb": str(glb), "report": str(report_file)}
        command = [exe, "-b", "--factory-startup", "--python-exit-code", "1", "--python", str(RUNNER),
                   "--", json.dumps(args)]
        env = None
        if sandbox.available():
            tmp = folder / ".tmp"
            tmp.mkdir(exist_ok=True)
            # The scripts that already ran stay as they were.
            read, write = [RUNNER.parent.parent.parent, library.root], [folder]
            if project := os.environ.get("STUDIO_REPO_ROOT"):
                if Path(project).is_dir():      # where a finished model is handed over
                    incoming = Path(project) / "apollo" / "incoming"
                    incoming.mkdir(parents=True, exist_ok=True)
                    read.append(Path(project))
                    write.append(incoming)
            command = sandbox.command(command, read=read, write=write, keep=r"/scripts/[0-9][0-9][0-9]-[^/]*\.py$")
            env = sandbox.environment(tmp)
        try:
            procs.run(command, log, cwd=folder, env=env, timeout_s=TIMEOUT)
        except procs.ProcessFailed as e:
            failed = path.with_suffix(".failed.py")
            path.rename(failed)
            why = script_error(e.tail) or "see " + str(log)
            raise ValueError(f"the script failed, nothing was changed: {why} (saved as {failed})") from None
        if not report_file.is_file():
            raise ValueError(f"Blender wrote no report; see {log}")
        report = {"script": str(path), "sandboxed": env is not None, **read_json(report_file), "images": []}
        if look and glb.is_file():
            try:      # the script has run and is saved: a picture that fails must not say otherwise
                outputs._blender("review_sheet.py", [glb, "--out", shots / "views.png", "--res", "500"], shots)
                report["images"] = [str(p) for p in (shots / "views.png", shots / "views_clay.png") if p.is_file()]
            except ValueError as e:
                report["warning"] = f"no pictures: {e}"
    return report
