"""The programs any app needs."""

from hephaestus.components import system

TOOLS = {
    "git": (1103, "Git", "fetches the engine's source", "https://git-scm.com/downloads", "GPL-2.0"),
    "node": (1104, "Node.js", "runs web games, the glTF Validator and Claude Code in the chat", "https://nodejs.org/en/download", "MIT"),
    "cmake": (1105, "CMake", "builds the engine", "https://cmake.org/download/", "BSD-3-Clause"),
    "uv": (1106, "uv", "creates the AI Python environment and installs its packages", "https://docs.astral.sh/uv/getting-started/installation/", "Apache-2.0 or MIT"),
}
ROWS = system.rows(TOOLS)
