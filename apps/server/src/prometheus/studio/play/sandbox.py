"""A run's steps inside the pipeline's sandbox."""

import os
import sys
from pathlib import Path

from prometheus.studio.env import pipeline_settings
from prometheus.studio.play.engines.base import Access, Engine
from prometheus.studio.play.model import Run, Step


def wrap(
    run: Run, steps: list[Step], data_dir: Path, engine: Engine, shots: Path
) -> list[Step] | None:
    """The steps inside the pipeline's sandbox: no network, nothing of the person's to read, and
    writes only to the game's folder and what this run makes. None where it isn't done."""
    if sys.platform != "darwin" or os.environ.get("APOLLO_SANDBOX") == "0":
        return None
    if run.kind not in engine.sandbox_kinds:
        return None
    access = Access(read=[], write=[run.folder], home=run.saves)
    if run.output:
        access.write.append(run.output.parent)
    if run.script:
        access.read.append(run.script)
    if not engine.access(run, data_dir, shots, access):
        return None
    tmp = access.home / ".tmp"
    tmp.mkdir(exist_ok=True)
    access.write += [access.home, tmp]  # the last is what sandbox.py makes the temporary folder
    settings = pipeline_settings()
    script = settings.pipeline_dir.parent / "hephaestus" / "src" / "hephaestus" / "sandbox.py"
    wrap = [settings.python, "-I", str(script)]
    if access.window:
        wrap.append("--window")
    # A copy's `.git` says where its repository is: Apollo runs git there, unsandboxed.
    wrap += ["--keep", r"/[.]git(/|$)"]
    for path in access.read:
        wrap += ["--read", str(path)]
    for path in access.write:
        wrap += ["--write", str(path)]
    run.home = access.home
    return [([*wrap, "--", *argv], timeout) for argv, timeout in steps]
