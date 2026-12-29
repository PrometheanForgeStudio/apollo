"""The open project's overview: its engine and the game's brief.

    <folder>/apollo/brief.md     what the game is, in the person's words
    <folder>/apollo/tasks.json   what is left to do (see task_list.py)
    <folder>/apollo/design/      how it works (see design.py)

All are files in the project, so they can be committed with the game.
"""

import logging

from prometheus.studio.pipeline import PipelineError, run_json
from prometheus.studio.project_files import home, write
from prometheus.studio.projects import Project, ProjectError

log = logging.getLogger(__name__)


def engine(project: Project) -> dict | None:
    """The game's engine, detected by the pipeline, which also records it in project.json."""
    if not project.folder or not project.folder.is_dir():
        return None
    try:
        return run_json(project, "asset", "engine")["engine"]
    except PipelineError:
        log.warning("couldn't detect the engine of %s", project.folder, exc_info=True)
        return None


def unreal_version(project: Project) -> str:
    """The newest installed Unreal, for a new game; empty when there is none."""
    try:
        found = run_json(project, "asset", "unreal-engines")["engines"]
    except PipelineError:
        log.warning("couldn't look for Unreal", exc_info=True)
        return ""
    return found[0] if found else ""


def brief(project: Project) -> str:
    path = home(project) / "brief.md"
    try:
        return path.read_text("utf-8")
    except FileNotFoundError:
        return ""
    except (OSError, UnicodeDecodeError) as exc:
        raise ProjectError(f"Can't read {path}") from exc


def set_brief(project: Project, text: str) -> None:
    write(home(project) / "brief.md", text)
