"""How to work in Apollo: the skills an agent reads."""

from pathlib import Path

from pydantic_ai import ModelRetry, RunContext
from sqlmodel import Session

from prometheus.api.settings import load_ai_settings
from prometheus.assistant import knowledge
from prometheus.studio.env import pipeline_settings
from prometheus.tooling import ToolContext


def skills_root() -> Path:
    return pipeline_settings().pipeline_dir / "skills"


def _skill_folders(ctx: RunContext[ToolContext]) -> dict[str, Path]:
    """The skills the agent may see: the app's and the admin's own, minus the switched off."""
    with Session(ctx.deps.engine) as db:
        off = load_ai_settings(db).disabled_skills
    found = knowledge.skill_folders(ctx.deps.data_dir, [skills_root()])
    return {name: folder for name, (folder, _) in found.items() if name not in off}


def list_skills(ctx: RunContext[ToolContext]) -> list:
    """How to work in Apollo: read the skill that fits before creating, changing, reviewing or
    finishing an asset, or a task one of the admin's own skills covers. Each lists its reference
    files.
    """
    out = []
    for name, folder in sorted(_skill_folders(ctx).items()):
        files = sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*.md"))
        about = knowledge.read_skill_file(folder)[0]
        out.append({"name": name, "description": about, "files": files})
    return out


def read_skill(ctx: RunContext[ToolContext], name: str, path: str = "SKILL.md") -> str:
    """One skill, or one of its reference files.

    Args:
        name: From list_skills.
        path: From that skill's files.
    """
    root = _skill_folders(ctx).get(name)
    if root is None:
        raise ModelRetry("No such skill file; see list_skills")
    root = root.resolve()
    target = (root / path).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        raise ModelRetry("No such skill file; see list_skills")
    return target.read_text("utf-8")
