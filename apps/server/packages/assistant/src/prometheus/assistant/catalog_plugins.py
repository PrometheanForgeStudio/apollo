"""The catalogs of MCP servers and of agent plugins: what a repository holds that the app can
use. A plugin's skills and MCP servers are taken; its commands, subagents and hooks are listed
as left out. The app's own plugins are a different thing (prometheus.plugins)."""

import json
import re
from pathlib import Path

from prometheus.assistant import catalog_skills
from prometheus.catalog import Entry, Kind
from prometheus.sources import SourceError

MANIFESTS = (".claude-plugin/plugin.json", ".codex-plugin/plugin.json", "plugin.json")
MCP_FILES = (".mcp.json", "mcp.json")
LEFT_OUT = ("commands", "agents", "hooks", "hooks.json")
VARIABLE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


def _json(path: Path) -> dict:
    try:
        said = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return said if isinstance(said, dict) else {}


def _servers(root: Path) -> list[Entry]:
    found: dict[str, dict] = {}
    for name in (*MANIFESTS, *MCP_FILES):
        said = _json(root / name).get("mcpServers")
        if isinstance(said, str) and ".." not in Path(said).parts:
            said = _json(root / said).get("mcpServers")
        for server, config in said.items() if isinstance(said, dict) else []:
            if NAME.fullmatch(server) and isinstance(config, dict):
                found.setdefault(server, config)
    return [
        Entry(
            name=name,
            type="mcp",
            description=str(config.get("url") or config.get("command") or "")[:200],
            config=config,
        )
        for name, config in sorted(found.items())
    ]


def find_servers(root: Path) -> list[Entry]:
    if found := _servers(root):
        return found
    raise SourceError("There is no MCP server there: no .mcp.json or mcp.json names one")


def find_plugin(root: Path) -> list[Entry]:
    try:
        skills = catalog_skills.find(root)
    except SourceError:
        skills = []
    usable = [*skills, *_servers(root)]
    if not usable:
        raise SourceError("There is nothing there the app can use: no skill and no MCP server")
    left = [
        Entry(name=name, type="left-out", description="Not used by this app")
        for name in LEFT_OUT
        if (root / name).exists()
    ]
    return [*usable, *left]


def transport(config: dict, root: Path, data: Path) -> dict | None:
    """An entry's config as the app starts it, or None if it needs something it was not given.

    Only the folders a plugin may name are filled in; no value of this server's environment is."""
    known = {"PLUGIN_ROOT": str(root), "PLUGIN_DATA": str(data)}
    known |= {
        f"{agent}_{key}": value for agent in ("CLAUDE", "CURSOR") for key, value in known.items()
    }

    def filled(value: object) -> str | None:
        text = VARIABLE.sub(lambda m: known.get(m[1], m[0]), str(value))
        return None if VARIABLE.search(text) else text

    if url := config.get("url"):
        url = filled(url)
        return {"type": "http", "url": url} if url else None
    command = filled(config.get("command") or "")
    args = [filled(arg) for arg in config.get("args") or []]
    if not command or None in args:
        return None
    env = {key: filled(value) for key, value in (config.get("env") or {}).items()}
    return {
        "type": "stdio",
        "command": command,
        "args": args,
        "env": {key: value for key, value in env.items() if value is not None},
    }


MCP = Kind("mcp", find_servers)
PLUGINS = Kind("plugins", find_plugin)
