"""Run a script in a background Blender: a Kiln one by name, or one of Apollo's by its path."""

from __future__ import annotations

from pathlib import Path

from tools.core import procs
from tools.core.providers.blender import blender_exe, script_error
from tools.core.storage import read_json


KILN = Path(__file__).resolve().parents[2] / "kiln"
SCRIPTS = Path(__file__).resolve().parents[1] / "blender_scripts"
TIMEOUT = 1800


def run_script(script: str, args: list, work: Path, ok: tuple[int, ...] = (0,)) -> str:
    exe = blender_exe()
    if not exe:
        raise ValueError("Blender not found (install Blender 4.2+ or set APOLLO_BLENDER)")
    log = work / "blender.log"
    log.unlink(missing_ok=True)
    try:
        procs.run([exe, "-b", "--factory-startup", "--python-exit-code", "1", "--python", KILN / script,
                   "--", *args], log, cwd=work, timeout_s=TIMEOUT)
    except procs.ProcessFailed as e:
        if e.returncode not in ok:    # print_check says FAIL with exit 3
            # The scripts say why on a line of their own: "fidelity_check: ..." or "FAILED ...".
            text = e.tail or ""
            why = [ln for ln in text.splitlines() if ln.startswith((f"{Path(script).stem}:", "FAILED"))]
            raise ValueError(why[-1][:500] if why else f"{script} failed: {script_error(text) or 'see ' + str(log)}") from None
    return log.read_text(encoding="utf-8", errors="replace")


def to_png(picture: Path, out: Path, work: Path) -> None:
    run_script(str(SCRIPTS / "to_png.py"), [picture, out], work)


def to_glb(model: Path, out: Path, work: Path) -> None:
    """A downloaded glTF or GLB as one GLB, through Blender."""
    run_script(str(SCRIPTS / "to_glb.py"), [model, out], work)


def studio_light(work: Path) -> Path:
    """One of the lights Blender ships. Blender says where: the program found may be a launcher."""
    log = work / "where.log"
    log.unlink(missing_ok=True)
    procs.run([blender_exe(), "-b", "--factory-startup", "--python-expr",
               "import bpy; print('APOLLO_LIGHT', bpy.utils.system_resource('DATAFILES'))"],
              log, cwd=work, timeout_s=120)
    for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("APOLLO_LIGHT "):
            light = Path(line.split(" ", 1)[1]) / "studiolights" / "world" / "studio.exr"
            if light.is_file():
                return light
    raise ValueError("Blender's studio light was not found")


def inspect_file(model: Path, work: Path) -> dict:
    """What is in a model file: nothing is changed, and nothing is added to the library."""
    out = work / "inspect.json"
    out.unlink(missing_ok=True)
    run_script(SCRIPTS / "inspect_model.py", [model.resolve(), out], work)
    return read_json(out)
