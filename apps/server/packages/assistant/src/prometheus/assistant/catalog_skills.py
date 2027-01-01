"""The catalog of skills: every folder with a SKILL.md in what was fetched."""

import re
from pathlib import Path

import yaml

from prometheus.assistant import knowledge
from prometheus.catalog import Entry, Kind
from prometheus.sources import SourceError


def _declared_name(folder: Path) -> str:
    """The `name` in the skill's header, or nothing."""
    header = re.match(r"---\n(.*?)\n---\n", (folder / "SKILL.md").read_text("utf-8"), re.S)
    try:
        about = yaml.safe_load(header[1]) if header else None
    except yaml.YAMLError:
        return ""
    return str(about.get("name") or "") if isinstance(about, dict) else ""


def find(root: Path) -> list[Entry]:
    """Folders starting with a dot are left out: they hold what the repository's own writers
    use. Of two skills of one name, the one nearer the top is taken."""
    found: dict[str, Entry] = {}
    files = (p.relative_to(root) for p in root.rglob("SKILL.md"))
    for path in sorted(files, key=lambda p: (len(p.parts), p)):
        if any(part.startswith(".") for part in path.parts):
            continue
        folder = root / path.parent
        try:
            # Its own name first: a folder may be called "plugin", and the repository's has none.
            name = _declared_name(folder)
            if not knowledge.SKILL_NAME.fullmatch(name):
                name = path.parent.name
            description = knowledge.read_skill_file(folder)[0]
        except (OSError, UnicodeDecodeError):
            continue
        if knowledge.SKILL_NAME.fullmatch(name):
            relative = path.parent.as_posix()
            found.setdefault(name, Entry(name=name, description=description, path=relative))
    if not found:
        raise SourceError("There is no skill there: no folder has a SKILL.md")
    return sorted(found.values(), key=lambda e: e.name)


KIND = Kind(knowledge.SKILL_CATALOG, find)
