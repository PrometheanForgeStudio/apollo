"""Fetch blender-kiln (MIT), whose tools rig and animate characters, at a pinned commit.

    python -m tools.core.kiln_setup --yes      (in packages/pipeline; needs git)

Only used when no blender-kiln is installed already (as a Claude Code plugin or skill).
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys

from tools.core import locate
from tools.lib.ai_defaults import kiln_home

REPO = "https://github.com/elithril/blender-kiln"
COMMIT = "63c229f7c2179c0e0557e1557914c16e20c55b4c"


def download() -> None:
    git = locate.find("git", env_var="APOLLO_GIT")
    if not git:
        raise RuntimeError("install Git first")
    folder = kiln_home()
    if folder.exists():
        raise RuntimeError(f"{folder} already exists: not overwritten")
    part = folder.with_name(folder.name + ".part")
    if part.exists():
        shutil.rmtree(part)          # a fetch of ours that stopped half way
    part.mkdir(parents=True)
    print(f"fetching {REPO} at {COMMIT}", flush=True)
    for args in (["init", "--quiet"], ["fetch", "--depth", "1", REPO, COMMIT],
                 ["checkout", "--quiet", "FETCH_HEAD"]):
        subprocess.run([git, "-C", str(part), *args], check=True)
    part.rename(folder)
    print(f"ready: {folder}", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--yes", action="store_true", help="download without asking")
    if not ap.parse_args().yes:
        print(f"This downloads {REPO}. Run again with --yes to agree.")
        return 1
    download()
    return 0


if __name__ == "__main__":
    sys.exit(main())
