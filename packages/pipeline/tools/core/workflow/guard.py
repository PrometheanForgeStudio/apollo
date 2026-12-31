"""Which files a run from the web may read."""

from __future__ import annotations

from pathlib import Path

from tools.core import profile
from tools.core.pipeline import PlanError, Stage


def refuse_files(stages: list[Stage], roots: list[str]) -> None:
    """Raise PlanError unless every file these stages would read is inside `roots`."""
    inside = [Path(r).expanduser().resolve() for r in roots]
    files_read = profile.current().files_read
    for stage in stages:
        # One at a time: a file is checked before the app opens it to find what else it names.
        for path in files_read(stage):
            if not any(path.expanduser().resolve().is_relative_to(root) for root in inside):
                raise PlanError(f"{stage.id}: {path} is not inside the project; run it from the command line")
