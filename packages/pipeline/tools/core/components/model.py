"""One row of the Downloads tab, and how Apollo installs and removes it."""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable


@dataclass
class Component:
    id: str
    name: str
    kind: str                          # "model" | "tool" | "python"
    purpose: str
    licence: str = ""
    source: str = ""
    size_gb: float | None = None       # what an install downloads
    installed: bool = False
    location: str = ""
    used_gb: float | None = None       # on disk now; files linked into two sets count in both
    needs: list[str] = field(default_factory=list)      # components to install first
    missing: str = ""
    installable: bool = False
    removable: bool = False
    hint: str = ""                     # what to do by hand when Apollo cannot
    terms: str = ""                    # to agree to before it can be installed or used
    agreed: str = ""                   # the country declared when agreeing
    command: str = ""                  # what an install runs, when that changes the system


@dataclass(frozen=True)
class Recipe:
    """What Apollo does for one component."""
    command: Callable[[Component], list[str]]             # the argv that installs it; its output is the progress log
    remove: Callable[[Component, Path], None] | None = None  # gets the component and its resolved folder
    env: Callable[[dict, Callable[[str], str]], None] | None = None   # adjusts the install's environment


def setup_module(name: str, *flags: str) -> Callable[[Component], list[str]]:
    """Install by running one of Apollo's own setup modules."""
    return lambda _: [sys.executable, "-u", "-m", f"tools.core.{name}", "--yes", *flags]


def used(folder: Path) -> float | None:
    if not folder.is_dir():
        return None
    return round(sum(p.stat().st_size for p in folder.rglob("*") if p.is_file()) / 1e9, 2)
