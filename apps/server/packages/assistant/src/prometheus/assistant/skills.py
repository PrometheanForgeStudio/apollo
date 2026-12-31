"""The skills an agent reads before a task: the app's and the admin's own, minus the switched off.

An app whose skills need more (hiding some for a project, searching a large set) has tools of the
same names in a feature of its own, which take the place of these.
"""

from collections.abc import Sequence
from pathlib import Path

from pydantic_ai import ModelRetry, RunContext, Tool
from sqlmodel import Session

from prometheus.api.ai_settings import load_ai_settings
from prometheus.assistant import knowledge
from prometheus.tooling import ToolContext


def skill_tools(app_roots: Sequence[Path]) -> tuple[Tool, ...]:
    """`list_skills` and `read_skill`, over the folders of skills the app's features bring."""

    def folders(ctx: RunContext[ToolContext]) -> dict[str, tuple[Path, bool]]:
        with Session(ctx.deps.engine) as db:
            off = load_ai_settings(db).disabled_skills
        found = knowledge.skill_folders(ctx.deps.data_dir, app_roots)
        return {name: skill for name, skill in found.items() if name not in off}

    def list_skills(ctx: RunContext[ToolContext]) -> list[dict]:
        """How to do things in this app: read the skill that fits a task before you start it."""
        return [
            {
                "name": name,
                "description": knowledge.read_skill_file(folder)[0],
                "files": sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*.md")),
            }
            for name, (folder, _own) in sorted(folders(ctx).items())
        ]

    def read_skill(ctx: RunContext[ToolContext], name: str, path: str = "SKILL.md") -> str:
        """One skill, or one of its reference files.

        Args:
            name: From list_skills.
            path: From that skill's files.
        """
        found = folders(ctx).get(name)
        if found:
            root = found[0].resolve()
            target = (root / path).resolve()
            if target.is_relative_to(root) and target.is_file():
                return target.read_text("utf-8")
        raise ModelRetry("No such skill file; see list_skills")

    return (Tool(list_skills), Tool(read_skill))
