"""Lets a process other than the server import what startup plugins bring: a command line, or a
job the server starts. Standard library only, so that any Python can use it:

    from prometheus import plugin_paths

    plugin_paths.add()

The server tells the processes it starts where those plugins are. Run by hand, this looks in the
data folder, and takes only plugins whose files are exactly the ones approved.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

from prometheus.identity import APP

ENV = f"{APP.env_prefix}PLUGIN_PATH"


def folders(root: Path, data_dir: Path, name: str) -> list[str]:
    """What goes on the path for one plugin: where its code is, and the Python packages it
    needs."""
    server = root / "server"
    # With an `__init__.py` it is a package itself, as in plugins from before the standard.
    code = server if server.is_dir() and not (server / "__init__.py").is_file() else root
    packages = data_dir / "plugin-packages" / name
    return [str(code), *([str(packages)] if packages.is_dir() else [])]


def _as_approved(root: Path, files: dict[str, str]) -> bool:
    # Exactly those: a file more, a compiled one among them, would be run as well.
    found = [path for path in root.rglob("*") if not path.is_dir()]
    if len(found) != len(files):
        return False
    for path in found:
        wanted = files.get(path.relative_to(root).as_posix())
        if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != wanted:
            return False
    return True


def approved(data_dir: Path) -> list[str]:
    """The folders of the approved plugins that are parts of the app."""
    out = []
    for record_file in sorted((data_dir / "plugins").glob("*.json")):
        try:
            record = json.loads(record_file.read_text(encoding="utf-8"))
            server = record["manifest"].get("server") or {}
            root = record_file.with_suffix("")
            if server.get("startup") and _as_approved(root, record["files"]):
                out += folders(root, data_dir, root.name)
        except (OSError, ValueError, KeyError):
            continue  # not a record
    return out


def add(data_dir: Path | None = None) -> None:
    """Puts them at the end of this process's path: nothing of the app's is replaced."""
    given = os.environ.get(ENV)
    if given is None:
        default = os.environ.get(f"{APP.env_prefix}DATA_DIR") or f"~/.local/share/{APP.slug}"
        found = approved(data_dir or Path(default).expanduser())
    else:
        found = [folder for folder in given.split(os.pathsep) if folder]
    if not found:
        return
    # A compiled file written beside a plugin's would change it, and turn it off.
    sys.dont_write_bytecode = True
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    sys.path.extend(folder for folder in found if folder not in sys.path)
