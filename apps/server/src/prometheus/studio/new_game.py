"""A minimal new game from a template, as a Git repository with one commit."""

import re
import shutil
from pathlib import Path

from prometheus.studio.git import BuildError, run_git

SCENE = '[gd_scene format=3]\n\n[node name="Main" type="Node2D"]\n'


WEB_TEMPLATE = Path(__file__).with_name("web_template")
UNREAL_TEMPLATE = Path(__file__).with_name("unreal_template")
MODULE_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,19}")
"""An Unreal game's name is also its C++ module's."""


def _from_template(template: Path, folder: Path, names: dict[str, str]) -> None:
    """Copy a template, filling the placeholders in its paths and files."""

    def fill(text: str) -> str:
        for key, value in names.items():
            text = text.replace(key, value)
        return text

    for source in sorted(template.rglob("*")):
        if source.is_file():
            target = folder / fill(source.relative_to(template).as_posix())
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(fill(source.read_text("utf-8")), "utf-8")


def new_project(parent: Path, name: str, engine: str, version: str = "") -> Path:
    """A minimal game in a new folder, as a Git repository with one commit."""
    name = name.strip()
    if engine == "unreal" and not MODULE_NAME.fullmatch(name):
        raise BuildError(
            "An Unreal game's name is up to 20 letters, digits and _, not starting with a digit"
        )
    if not name or name.startswith(".") or re.search(r'[\\/:*?"<>|\x00-\x1f]', name):
        raise BuildError("Give the game a name that works as a folder name")
    if not parent.is_absolute() or not parent.is_dir():
        raise BuildError("Choose an existing folder (absolute path)")
    folder = parent / name
    if folder.exists() and (not folder.is_dir() or any(folder.iterdir())):
        raise BuildError(f"{folder} already exists and isn't empty")
    folder.mkdir(exist_ok=True)
    if engine == "threejs":
        shutil.copytree(WEB_TEMPLATE, folder, dirs_exist_ok=True)
        ignored = "node_modules/\ndist/\n"
    elif engine == "unreal":
        _from_template(UNREAL_TEMPLATE, folder, {"__NAME__": name, "__VERSION__": version})
        ignored = "Binaries/\nIntermediate/\nSaved/\nDerivedDataCache/\n*.xcworkspace\n"
    else:
        settings = (
            "config_version=5\n\n[application]\n\n"
            f'config/name="{name}"\nrun/main_scene="res://main.tscn"\n'
        )
        (folder / "project.godot").write_text(settings, "utf-8")
        (folder / "main.tscn").write_text(SCENE, "utf-8")
        ignored = ".godot/\n"
    (folder / ".gitignore").write_text(ignored, "utf-8")
    run_git(folder, "init", "--quiet")
    run_git(folder, "add", "--all")
    run_git(folder, "commit", "--quiet", "-m", "chore: new game")
    return folder
