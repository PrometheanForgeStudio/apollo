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

from muse import outputs
from hephaestus import procs, profile, sandbox
from hephaestus.assets import Library
from muse.providers.blender import blender_exe, script_error
from hephaestus.storage import FileLock, read_json, sha256, write_json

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


def blender(exe: str, args: dict, library: Path, folder: Path, keep: str | None = None) -> tuple[list[str], dict | None]:
    """The command that runs one build script, and its environment. On macOS it is sandboxed: it
    writes in `folder` and the project's apollo/incoming/ only."""
    command = [exe, "-b", "--factory-startup", "--python-exit-code", "1", "--python", str(RUNNER),
               "--", json.dumps({**args, "tools": str(profile.current().launch_folder or "")})]
    if not sandbox.available():
        return command, None
    tmp = folder / ".tmp"
    tmp.mkdir(exist_ok=True)
    read, write = [RUNNER.parent.parent.parent, library], [folder]
    if incoming := _incoming():       # where a finished model is handed over
        read.append(incoming.parent.parent)
        write.append(incoming)
    return sandbox.command(command, read=read, write=write, keep=keep), sandbox.environment(tmp)


def _incoming() -> Path | None:
    project = os.environ.get("STUDIO_REPO_ROOT")
    if not project or not Path(project).is_dir():
        return None
    incoming = Path(project) / "apollo" / "incoming"
    incoming.mkdir(parents=True, exist_ok=True)
    return incoming


def _stamps(folder: Path | None) -> dict[Path, int]:
    return {p: p.stat().st_mtime_ns for p in folder.rglob("*.glb") if p.is_file()} if folder else {}


def _note_handed(folder: Path, chain: dict, incoming: Path | None, before: dict[Path, int]) -> None:
    """Remember which scripts made each model this run handed over, so that its import knows."""
    made = [p for p, stamp in _stamps(incoming).items() if before.get(p) != stamp]
    if not made:
        return
    path = folder / "handed.json"
    handed = read_json(path) if path.is_file() else {}
    handed.update({sha256(p): chain for p in made})
    write_json(path, handed)


_STARTS = re.compile(r"^# Starts from: (.+)$", re.M)


def _chain(folder: Path, before_script: Path | None = None, until: float | None = None) -> dict:
    """The scripts that made work.blend, and what the first of them started from: as recorded, or
    for a folder from before that was done, read from the headers of the scripts."""
    path = folder / "chain.json"
    if until is None and path.is_file():
        return read_json(path)
    chain: dict = {"start": "new", "scripts": []}
    for script in sorted(folder.glob("[0-9][0-9][0-9]-*.py")):
        if script.name.endswith(".failed.py") or script == before_script:
            continue
        if until is not None and script.stat().st_mtime > until:
            continue
        found = _STARTS.search(script.read_text("utf-8"))
        start = found[1].strip() if found else "the previous script"
        if start != "the previous script":
            chain = {"start": "new" if start == "an empty scene" else start, "scripts": []}
        chain["scripts"].append(script.name)
    return chain


def history(asset_dir: Path, digest: str, imported_at: float | None) -> dict | None:
    """The scripts that made an imported model: {"start": "new" or a version, "steps": [(name, code)]}.

    Known by the file's hash. `imported_at` stands in for a model handed over before hashes were
    kept: the scripts that had run by then. None when no script made it."""
    folder = asset_dir / "scripts"
    handed = folder / "handed.json"
    chain = read_json(handed).get(digest) if handed.is_file() else None
    if chain is None and imported_at is not None and folder.is_dir():
        chain = _chain(folder, until=imported_at)
    steps = []
    for name in (chain or {}).get("scripts", []):
        script = folder / name
        if not script.is_file():
            return None      # a step is missing: the rest would not build the model
        code = script.read_text("utf-8")
        if code.startswith("# Build script of") and "import mathutils\n\n" in code:
            code = code.split("import mathutils\n\n", 1)[1]    # the runner provides these again
        steps.append((name[4:-3].replace("-", " "), code))
    return {"start": chain["start"], "steps": steps} if steps else None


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
        # The scripts that already ran stay as they were.
        command, env = blender(exe, {"script": str(path), "blend": str(blend),
                                     "source": str(source) if source else None,
                                     "model": str(model) if model else None, "glb": str(glb),
                                     "report": str(report_file)}, library.root, folder,
                               keep=r"/scripts/[0-9][0-9][0-9]-[^/]*\.py$")
        chain = _chain(folder, path) if source else {"start": start if model else "new", "scripts": []}
        incoming = _incoming()
        before = _stamps(incoming)
        try:
            procs.run(command, log, cwd=folder, env=env, timeout_s=TIMEOUT)
        except procs.ProcessFailed as e:
            failed = path.with_suffix(".failed.py")
            path.rename(failed)
            why = script_error(e.tail) or "see " + str(log)
            raise ValueError(f"the script failed, nothing was changed: {why} (saved as {failed})") from None
        chain["scripts"] = [*chain["scripts"], path.name]
        write_json(folder / "chain.json", chain)
        _note_handed(folder, chain, incoming, before)
        if not report_file.is_file():
            raise ValueError(f"Blender wrote no report; see {log}")
        report = {"script": str(path), "sandboxed": env is not None, **read_json(report_file), "images": []}
        if look and glb.is_file():
            try:      # the script has run and is saved: a picture that fails must not say otherwise
                outputs.run_script("review_sheet.py", [glb, "--out", shots / "views.png", "--res", "500"], shots)
                report["images"] = [str(p) for p in (shots / "views.png", shots / "views_clay.png") if p.is_file()]
            except ValueError as e:
                report["warning"] = f"no pictures: {e}"
    return report
