"""The Blender Foundation's MCP server (Blender Lab, GPL-3.0-or-later): lets an agent work in the
Blender a person has open.

Apollo fetches it at a pinned commit into its own engines folder, puts the add-on into Blender and
gives the server to the agents it runs. Code sent this way runs at once: Apollo asks for no approval
and keeps no version of it. It is offered to an agent only while a skill that needs it is switched
on (docs/DECISIONS/0014). Nothing of it is in this repository.

    python -m tools.core.blender_mcp --yes      (in packages/pipeline: install it)
"""

from __future__ import annotations

import argparse
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

from hephaestus import locate
from muse.providers.blender import blender_exe

REPOSITORY = "https://projects.blender.org/lab/blender_mcp.git"
VERSION = "1.0.3"
COMMIT = "2cea8d566dde07fbac28a61d698909d69724e853"      # the tag v1.0.3
EXTENSION = "mcp"                                        # the add-on's id in its manifest
# What that version's server offers, so that an agent is not asked about each call (ADR 0014).
TOOLS = tuple("""execute_blender_code execute_blender_code_for_cli get_blendfile_summary_datablocks
get_blendfile_summary_missing_files get_blendfile_summary_of_linked_libraries get_blendfile_summary_path_info
get_blendfile_summary_usage_guess get_object_detail_summary get_objects_summary get_python_api_docs
get_screenshot_of_area_as_image get_screenshot_of_window_as_image get_screenshot_of_window_as_json
jump_to_tab_by_name jump_to_tab_by_space_type jump_to_view3d_object_by_name jump_to_view3d_object_data_by_name
render_thumbnail_to_path render_viewport_to_path search_api_docs search_manual_docs
get_blendfile_summary_datablocks_for_cli get_blendfile_summary_missing_files_for_cli
get_blendfile_summary_of_linked_libraries_for_cli get_blendfile_summary_path_info_for_cli
get_blendfile_summary_usage_guess_for_cli""".split())
PORT = 9876
HELPERS = Path(__file__).resolve().parents[2] / "blender_scripts"   # `common`, for code sent to Blender
START = HELPERS / "start_mcp.py"


def folder() -> Path:
    override = os.environ.get("APOLLO_BLENDER_MCP_DIR")
    return Path(override).expanduser() if override else Path.home() / "apollo" / "engines" / "blender-mcp"


def server() -> Path:
    scripts = ("Scripts", "blender-mcp.exe") if sys.platform == "win32" else ("bin", "blender-mcp")
    return folder().joinpath("venv", *scripts)


def _config() -> Path:
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Blender"
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming") / "Blender Foundation" / "Blender"
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "blender"


def addon() -> Path | None:
    """The add-on in Blender's extensions, the newest Blender first."""
    for found in sorted(_config().glob(f"*/extensions/user_default/{EXTENSION}/blender_manifest.toml"), reverse=True):
        return found.parent
    return None


def status() -> dict:
    ready = server().is_file() and addon() is not None
    return {"installed": ready, "command": str(server()) if ready else "", "version": VERSION, "tools": list(TOOLS)}


def install() -> None:
    git, uv, exe = locate.find("git"), locate.find("uv", env_var="APOLLO_UV"), blender_exe()
    if not (git and uv and exe):
        raise RuntimeError("the Blender MCP server needs Git, uv and Blender 5.1 or newer")
    source = folder() / "source"
    source.mkdir(parents=True, exist_ok=True)

    def run(*args: object) -> str:
        print("$", *args, flush=True)
        return subprocess.run([str(a) for a in args], check=True, stdin=subprocess.DEVNULL, capture_output=True,
                              text=True, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"}).stdout

    if not (source / ".git").is_dir():
        run(git, "-C", source, "init", "-q")
    run(git, "-C", source, "fetch", "-q", "--depth", "1", REPOSITORY, COMMIT)
    run(git, "-C", source, "checkout", "-q", "--detach", "FETCH_HEAD")
    if run(git, "-C", source, "rev-parse", "HEAD").strip() != COMMIT:
        raise RuntimeError("the download is not the pinned commit: not installed")
    run(uv, "venv", "--allow-existing", folder() / "venv")
    python = server().with_name("python.exe" if sys.platform == "win32" else "python")
    run(uv, "pip", "install", "--python", python, source / "mcp")
    packed = folder() / "addon.zip"
    root = source / "addon" / "blender_mcp_addon"
    with zipfile.ZipFile(packed, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(root.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                archive.write(path, path.relative_to(root).as_posix())
    # Installed, not enabled: the Blender Apollo opens turns it on for that session.
    print(run(exe, "-b", "--command", "extension", "install-file", "-r", "user_default", packed), flush=True)
    if not addon():
        raise RuntimeError("Blender did not install the add-on: it needs Blender 5.1 or newer")
    print(f"ready: {server()}", flush=True)


def remove() -> None:
    exe = blender_exe()
    if exe and addon():
        subprocess.run([exe, "-b", "--command", "extension", "remove", EXTENSION], check=False,
                       stdin=subprocess.DEVNULL, capture_output=True)
    if (folder() / "source" / ".git").is_dir():     # only a folder Apollo made
        shutil.rmtree(folder())


def listening(port: int = PORT) -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def open_blender(wait_s: float = 60) -> dict:
    """Start Blender with the add-on's server running, unless one is already listening."""
    if listening():
        return {"opened": False, "port": PORT, "helpers": str(HELPERS)}
    if not addon():
        raise ValueError("add Blender MCP from Models & tools first")
    exe = blender_exe()
    if not exe:
        raise ValueError("Blender was not found")
    log = Path(tempfile.gettempdir()) / "apollo-blender-mcp.log"
    detached = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if sys.platform == "win32" else {
        "start_new_session": True}
    with log.open("wb") as out:       # it stays open after Apollo: the person closes it
        # The add-on only listens with online access on; this is for this session, not saved.
        blender = subprocess.Popen([exe, "--online-mode", "--python", str(START)], stdin=subprocess.DEVNULL,
                                   stdout=out, stderr=out, **detached)
    until = time.monotonic() + wait_s
    while time.monotonic() < until:
        if listening():
            return {"opened": True, "port": PORT, "helpers": str(HELPERS)}
        if blender.poll() is not None:
            break
        time.sleep(0.5)
    raise ValueError(f"Blender did not start the server (it needs a screen); see {log}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--yes", action="store_true", help="download and install without asking")
    if not ap.parse_args().yes:
        print("This downloads the Blender Lab MCP server and its Python packages. Run again with --yes to agree.")
        return 1
    install()
    return 0


if __name__ == "__main__":
    sys.exit(main())
