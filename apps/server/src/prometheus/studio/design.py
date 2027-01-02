"""The game's design document: one Markdown page per subject in `<folder>/apollo/design/`.

The brief says what the game is; these pages say how it works. They are files of the project, so
they are committed with the game and any agent can read them.
"""

import re
from pathlib import Path

from muse_server.projects import Project, ProjectError
from prometheus.studio.names import HOME

PAGE = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
MAX_CHARS = 100_000

SUGGESTED = {
    "core-loop": "What the player does every few seconds, every few minutes and across sessions, "
    "and why they want to do it again.",
    "mechanics": "Each rule of the game: what triggers it, what it changes, its numbers, and how "
    "it combines with the others.",
    "content": "Characters, enemies, items and abilities: what each does and what sets it apart.",
    "levels": "The places or stages, in order: what each adds and how hard it is.",
    "controls-and-ui": "Inputs, screens and what each shows. What a new player sees first.",
    "art": "The look: style, palette, sizes, and the list of art the game needs.",
    "audio": "Music and sound effects: what plays when.",
    "story": "Setting, characters' voices and the text the game shows.",
    "technical": "Platforms, performance budget, save data and how the code is laid out.",
    "milestones": "What has to be playable at each step, and what 'done' means for it.",
}
"""Pages most games need, with what to write in each."""


def title(name: str) -> str:
    return name.replace("-", " ").capitalize()


def _folder(project: Project) -> Path:
    if not project.folder or not project.folder.is_dir():
        raise ProjectError("Open a folder first")
    return project.folder / HOME / "design"


def _path(project: Project, name: str) -> Path:
    if not PAGE.fullmatch(name):
        raise ProjectError("A page's name is lower case letters, digits and dashes")
    folder = _folder(project)
    path = folder / f"{name}.md"
    # The project comes from elsewhere: a link in it must not lead writes outside.
    if folder.is_symlink() or path.is_symlink():
        raise ProjectError(f"{path} is a link: Apollo doesn't follow it")
    return path


def pages(project: Project) -> list[dict]:
    """The pages there are, suggested ones first and in their order."""
    folder = _folder(project)
    found = {p.stem: p for p in folder.glob("*.md") if PAGE.fullmatch(p.stem)}
    order = [n for n in SUGGESTED if n in found] + sorted(n for n in found if n not in SUGGESTED)
    return [{"name": n, "title": title(n), "size": found[n].stat().st_size} for n in order]


def read(project: Project, name: str) -> str:
    """A page's text; empty when it isn't written yet."""
    path = _path(project, name)
    try:
        return path.read_text("utf-8")
    except FileNotFoundError:
        return ""
    except (OSError, UnicodeDecodeError) as exc:
        raise ProjectError(f"Can't read {path}") from exc


def replaced(text: str, old: str, new: str) -> str:
    """`text` with its one `old` replaced by `new`."""
    count = text.count(old) if old else 0
    if count != 1:
        found = "isn't in the page" if not count else f"is in the page {count} times"
        raise ProjectError(f"The text to replace {found}: give a passage that occurs exactly once")
    return text.replace(old, new)


def write(project: Project, name: str, text: str) -> None:
    """Save a page. An empty text removes it."""
    path = _path(project, name)
    if len(text) > MAX_CHARS:
        raise ProjectError("That page is too long: split it into more pages")
    if not text.strip():
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.tmp")
    tmp.write_text(text, "utf-8")
    tmp.replace(path)
