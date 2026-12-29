"""The open project and the game team."""

from pydantic_ai import ModelRetry, RunContext

from prometheus.studio import team
from prometheus.studio.agent_context import active_project
from prometheus.studio.projects import ProjectStore
from prometheus.tooling import ToolContext


def studio_project(ctx: RunContext[ToolContext]) -> dict:
    """The project opened last: its folder, asset library and source-assets folder."""
    p = active_project(ctx)
    return {
        "name": p.name,
        "title": p.title,
        "folder": str(p.folder) if p.folder else None,
        "repo_root": str(p.repo_root) if p.repo_root else None,
        "library": str(p.library),
        "source_assets": str(p.source_assets),
    }


def list_team(ctx: RunContext[ToolContext]) -> list:
    """The game team: the specialists there are and what each does. Use it to give tasks a role,
    and to brief a helper of your own.
    """
    found = team.roles(ProjectStore(ctx.deps.data_dir).active())
    return [
        {"name": r.name, "title": r.title, "description": r.description, "lead": r.lead}
        for r in found.values()
    ]


def read_role(ctx: RunContext[ToolContext], name: str) -> str:
    """How one specialist works. Follow it when working as that role, or give it to the helper
    that does.

    Args:
        name: From list_team.
    """
    found = team.roles(ProjectStore(ctx.deps.data_dir).active()).get(name)
    if found is None:
        raise ModelRetry("No such role; see list_team")
    return team.briefing(found)
