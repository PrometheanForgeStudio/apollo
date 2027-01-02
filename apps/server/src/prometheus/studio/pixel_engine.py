"""pixel-engine's MCP server, for every agent while it is installed (ADR 0015).

Installing it on Models & tools is the person's yes. Its scripts read and write only the project's
`apollo/incoming/`, so a picture reaches the game or the library through Apollo's own tools."""

import logging
from pathlib import Path

from muse.models.pixel_engine import install
from muse_server.projects import ProjectStore
from prometheus.studio.names import HOME
from prometheus.tooling import LocalMcp

log = logging.getLogger(__name__)

NOTE = (
    "The pixel-engine tools draw pixel art with scripts, and look at PNG and .ase files. They run "
    "at once, with no Approve card, and read and write only {folder}: give full paths inside it. "
    "To keep a picture as an asset, run a pipeline that imports it, such as sprite-2d with "
    "source=import."
)


def local_mcp(data_dir: Path) -> list[LocalMcp]:
    found = install.status()
    if not found["installed"]:
        return []
    repo = ProjectStore(data_dir).active().repo_root
    if not repo or not repo.is_dir():
        return []
    folder = repo / HOME / "incoming"
    try:
        folder.mkdir(parents=True, exist_ok=True)
        if not folder.resolve().is_relative_to(repo.resolve()):
            log.warning("%s leads out of the project: pixel-engine is not offered", folder)
            return []
    except OSError:
        log.warning("couldn't make %s", folder, exc_info=True)
        return []
    return [
        LocalMcp(
            "pixel-engine",
            found["command"],
            tuple(found["tools"]),
            NOTE.format(folder=folder),
            ("mcp", "--allow", str(folder)),
        )
    ]
