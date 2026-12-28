"""The steps of running a Unity game that are not Unity's own. Run as a program by `play`.

copy <game> <copy>   bring Apollo's copy of the project up to date
play <built> [...]   start the built player
"""

import os
import re
import shutil
import sys
from pathlib import Path

COPIED = ("Assets", "Packages", "ProjectSettings")
"""A Unity project is these; Library is what the editor makes of them, and stays with the copy."""
CAPTURE = Path(__file__).with_name("unity_capture") / "ApolloCapture.cs"


def mirror(source: Path, target: Path) -> None:
    """Make `target` hold what `source` holds, copying only what changed."""
    target.mkdir(parents=True, exist_ok=True)
    wanted = {p.name: p for p in source.iterdir() if not p.is_symlink()}
    for old in target.iterdir():
        kept = wanted.get(old.name)
        if kept is None or kept.is_dir() != old.is_dir():
            shutil.rmtree(old) if old.is_dir() else old.unlink()
    for name, found in wanted.items():
        made = target / name
        if found.is_dir():
            mirror(found, made)
            continue
        stat = found.stat()
        if made.is_file() and (made.stat().st_size, made.stat().st_mtime_ns) == (
            stat.st_size,
            stat.st_mtime_ns,
        ):
            continue
        shutil.copy2(found, made)


def copy(game: Path, project: Path) -> None:
    for name in COPIED:
        if (game / name).is_dir():
            mirror(game / name, project / name)
    added = project / "Assets" / "ApolloCapture"
    added.mkdir(parents=True, exist_ok=True)
    shutil.copy2(CAPTURE, added / CAPTURE.name)
    # Another company name puts the copy's saves apart from the person's.
    settings = project / "ProjectSettings" / "ProjectSettings.asset"
    text = settings.read_text("utf-8")
    settings.write_text(
        re.sub(r"^(\s*companyName:).*$", r"\1 ApolloRuns", text, flags=re.MULTILINE), "utf-8"
    )


def player(built: Path) -> str:
    """The program inside what Unity built: a Mac one is a folder."""
    if built.suffix == ".app":
        return str(next((built / "Contents" / "MacOS").iterdir()))
    return str(built)


def main(args: list[str]) -> None:
    if args[0] == "copy":
        copy(Path(args[1]), Path(args[2]))
        return
    program = player(Path(args[1]))
    sys.stdout.flush()
    # Replaced, not started: Stop ends the game itself.
    os.execv(program, [program, *args[2:]])


if __name__ == "__main__":
    main(sys.argv[1:])
