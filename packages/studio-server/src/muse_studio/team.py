"""The team: specialists with a job of their own.

A role is a Markdown file: a header naming it and the kinds of tools it uses, then how it works.
The app has its own, and a project adds or replaces them in its `team/` folder, so they are
committed with it. A role only narrows what an agent may use: whatever needs the Approve card
still does.
"""

import logging
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from muse_studio.host import host
from muse_studio.projects import Project

log = logging.getLogger(__name__)

NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
MAX_CHARS = 20_000
MAX_ROLES = 40

@dataclass(frozen=True)
class Role:
    name: str
    title: str
    description: str
    instructions: str
    groups: tuple[str, ...] = ()
    lead: bool = False
    """Runs the team, so is never delegated to."""
    own: bool = False
    """From the project's folder."""
    skills: tuple[str, ...] = ()
    """The skills it reads first, named in its file."""

    @property
    def tools(self) -> frozenset[str]:
        return frozenset(host().everyone_tools).union(*(host().tool_groups[g] for g in self.groups))


def _read(path: Path, own: bool) -> Role | None:
    """A role file; None when it can't be one, so a typo in one doesn't take the team away."""
    try:
        if path.stat().st_size > MAX_CHARS:
            raise ValueError("too long")
        header = re.match(r"---\r?\n(.*?)\r?\n---\r?\n(.*)", path.read_text("utf-8"), re.S)
        about = yaml.safe_load(header[1]) if header else None
        if not isinstance(about, dict) or not header:
            raise ValueError("no header")
        groups = about.get("tools") or []
        skills = about.get("skills") or []
        if not isinstance(groups, list) or not isinstance(skills, list):
            raise ValueError("tools and skills are lists")
    except (OSError, UnicodeDecodeError, yaml.YAMLError, ValueError) as exc:
        log.warning("can't read the role %s: %s", path, exc)
        return None
    return Role(
        name=path.stem,
        title=str(about.get("title") or path.stem.replace("-", " ").capitalize())[:80],
        description=str(about.get("description") or "")[:300],
        instructions=header[2].strip(),
        groups=tuple(g for g in groups if g in host().tool_groups),
        lead=bool(about.get("lead")),
        own=own,
        skills=tuple(str(name)[:64] for name in skills[:20]),
    )


def roles(project: Project | None = None) -> dict[str, Role]:
    """Every role by name, the project's own replacing the app's of the same name."""
    folders = [(host().roles, False)]
    if project and project.folder:
        theirs = project.folder / host().home / "team"
        # The project comes from elsewhere: a link in it must not lead reads outside.
        if not theirs.is_symlink() and not theirs.parent.is_symlink():
            folders.append((theirs, True))
    found: dict[str, Role] = {}
    for folder, own in folders:
        for path in sorted(folder.glob("*.md"))[:MAX_ROLES]:
            if NAME.fullmatch(path.stem) and not path.is_symlink() and (role := _read(path, own)):
                found[role.name] = role
    return found


def briefing(role: Role) -> str:
    """What an agent working as this role is told."""
    said = f"You work as the {host().noun}'s {role.title}.\n\n{role.instructions}"
    if role.skills:
        said += f"\n\nRead these skills with read_skill first: {', '.join(role.skills)}."
    return said
