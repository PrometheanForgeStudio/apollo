"""The game team: specialists with a job of their own.

A role is a Markdown file: a header naming it and the kinds of tools it uses, then how it works.
Apollo's are in `roles/`; a game adds or replaces them in `<folder>/apollo/team/<name>.md`, so
they are committed with it. A role only narrows what an agent may use: whatever needs the Approve
card still does.
"""

import logging
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from prometheus.studio.projects import HOME, Project

log = logging.getLogger(__name__)

BUILT_IN = Path(__file__).with_name("roles")
NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
MAX_CHARS = 20_000
MAX_ROLES = 40

EVERYONE = (
    "studio_project",
    "list_skills",
    "read_skill",
    "game_overview",
    "read_design",
    "game_log",
    "game_picture",
)
TOOL_GROUPS = {
    "design": ("write_design", "edit_design"),
    "plan": ("plan_task", "update_task"),
    "code": ("run_editor_script", "install_packages"),
    "play": ("start_game", "game_input", "game_watch", "stop_game"),
    "balance": ("simulate_game",),
    "export": ("export_game",),
    "assets": (
        "list_assets",
        "show_asset",
        "view_model",
        "view_reference",
        "check_model",
        "list_pipelines",
        "plan_pipeline",
        "list_providers",
        "list_commands",
        "run_command",
        "list_runs",
        "read_run_log",
        "read_script_log",
        "create_asset",
        "propose_run",
        "run_build_script",
        "search_polyhaven",
        "get_polyhaven",
    ),
}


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
    """From the game's folder."""

    @property
    def tools(self) -> frozenset[str]:
        return frozenset(EVERYONE).union(*(TOOL_GROUPS[g] for g in self.groups))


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
        if not isinstance(groups, list):
            raise ValueError("tools is a list")
    except (OSError, UnicodeDecodeError, yaml.YAMLError, ValueError) as exc:
        log.warning("can't read the role %s: %s", path, exc)
        return None
    return Role(
        name=path.stem,
        title=str(about.get("title") or path.stem.replace("-", " ").capitalize())[:80],
        description=str(about.get("description") or "")[:300],
        instructions=header[2].strip(),
        groups=tuple(g for g in groups if g in TOOL_GROUPS),
        lead=bool(about.get("lead")),
        own=own,
    )


def roles(project: Project | None = None) -> dict[str, Role]:
    """Every role by name, the game's own replacing Apollo's of the same name."""
    folders = [(BUILT_IN, False)]
    if project and project.folder:
        theirs = project.folder / HOME / "team"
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
    return f"You work as the game's {role.title}.\n\n{role.instructions}"
