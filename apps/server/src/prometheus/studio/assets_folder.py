"""Where a project's published assets go."""

from prometheus.studio.pipeline import run_json
from prometheus.studio.projects import Project, ProjectError, is_project, marker


def assets_dir(project: Project) -> str | None:
    """Where published assets go in an open folder, written down the first time. None otherwise."""
    if not project.folder or not is_project(project.folder):
        return None
    if not marker(project.folder).get("assets_dir"):
        set_assets_dir(project)
    return str(marker(project.folder)["assets_dir"])


def set_assets_dir(project: Project, value: str | None = None) -> None:
    """Choose it, or with no value write down the default for this kind of game."""
    # The pipeline does the publishing, so it owns the rules.
    if not project.folder:
        raise ProjectError("Open a folder first")
    run_json(project, "asset", "assets-dir", *([] if value is None else [f"--set={value}"]))
