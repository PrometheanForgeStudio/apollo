"""Blender MCP, only for the skills that need it (ADR 0014).

A skill needs it when its SKILL.md front matter `allowed-tools` names a `mcp__blender__` or
`mcp__Blender__` tool. While a switched-on skill does, and the server is installed, Apollo's
assistant and the agents it runs are given the server."""

import logging
import re
from pathlib import Path

from sqlalchemy import Engine
from sqlmodel import Session

from hephaestus_server.process import PipelineError, run_json
from muse_studio.projects import ProjectStore
from prometheus.api.ai_settings import load_ai_settings
from prometheus.assistant import knowledge
from prometheus.studio.tools.skills import skills_root
from prometheus.tooling import LocalMcp

log = logging.getLogger(__name__)

NOTE = (
    "The blender_* tools work in the Blender open on this computer, and are there for the skills "
    "that ask for Blender MCP. They run at once, with no Approve card, outside any sandbox, and "
    "the code is not kept. Call open_blender before the first one. Keep a result by exporting a "
    "GLB to apollo/incoming/ and importing it with import_project_model. For everything else use "
    "run_build_script."
)

_engines: dict[Path, Engine] = {}
"""The database of each running app, by data folder: the switched-off skills are in it."""


def watch(data_dir: Path, engine: Engine | None) -> None:
    if engine is None:
        _engines.pop(data_dir, None)
    else:
        _engines[data_dir] = engine


def _names_blender(folder: Path) -> bool:
    try:
        text = (folder / "SKILL.md").read_text("utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return False
    # Read without a YAML parser: agents accept headers that are not valid YAML.
    header = re.match(r"---\n(.*?)\n---", text, re.S)
    allowed = header and re.search(r"^allowed-tools:(.*(?:\n[ \t-].*)*)", header[1], re.M)
    return bool(allowed and re.search(r"mcp__[Bb]lender__", allowed[1]))


def needed(data_dir: Path, engine: Engine) -> bool:
    """Whether a switched-on skill needs Blender MCP."""
    with Session(engine) as db:
        off = load_ai_settings(db).disabled_skills
    found = knowledge.skill_folders(data_dir, [skills_root()])
    return any(_names_blender(folder) for name, (folder, _) in found.items() if name not in off)


def local_mcp(data_dir: Path) -> list[LocalMcp]:
    engine = _engines.get(data_dir)
    if engine is None or not needed(data_dir, engine):
        return []
    try:
        project = ProjectStore(data_dir).active()
        found = run_json(project, "blender-mcp", "status", timeout=30)
    except (PipelineError, OSError):
        log.warning("couldn't ask whether Blender MCP is installed", exc_info=True)
        return []
    if not found["installed"]:
        return []
    return [LocalMcp("blender", found["command"], tuple(found["tools"]), NOTE)]
