"""Blender MCP for the chat's agents, when it is installed (ADR 0010)."""

import logging
from pathlib import Path

from prometheus.studio.pipeline import PipelineError, run_json
from prometheus.studio.projects import ProjectStore
from prometheus.tooling import LocalMcp

log = logging.getLogger(__name__)

NOTE = (
    "The blender_* tools work in the Blender open on this computer. They run at once, with no "
    "Approve card. Before the first one, call open_blender and read_skill change-asset "
    "references/blender-mcp.md."
)


def local_mcp(data_dir: Path) -> list[LocalMcp]:
    try:
        found = run_json(ProjectStore(data_dir).active(), "blender", "status", timeout=30)
    except (PipelineError, OSError):
        log.warning("couldn't ask whether Blender MCP is installed", exc_info=True)
        return []
    if not found["installed"]:
        return []
    return [LocalMcp("blender", found["command"], tuple(found["tools"]), NOTE)]
