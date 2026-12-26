"""The Blender helper scripts in tools/blender_helpers/, for people and agents working in Blender by hand.

Each script's docstring says what it does and has a `Run (live|headless|internal): ...` line. The list is
read from those, so it cannot drift. Vendored from image-to-3dlab (Apache-2.0, commit 019edc4).
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "blender_helpers"
_RUN = re.compile(r"^Run \((live|headless|internal)[^)]*\):\s*(.+)$", re.MULTILINE)
HOW = {
    "live": "drives your open Blender through the BlenderMCP add-on on port 9876: open Blender and connect it first",
    "headless": "starts its own background Blender; yours does not need to be open",
    "internal": "part of another helper; not run on its own",
    "every_script": "Run from the folder given as `root` with a Python that has numpy and Pillow. The top of each "
                    "script says why it exists and its limits.",
}


def catalog() -> dict:
    helpers = []
    for path in sorted((ROOT / "scripts").glob("*.py")):
        doc = ast.get_docstring(ast.parse(path.read_text(encoding="utf-8"))) or ""
        run = _RUN.search(doc)
        if run:
            helpers.append({"script": path.name, "does": doc.strip().splitlines()[0], "mode": run[1],
                            "run": run[2].strip(), "path": str(path)})
    return {"root": str(ROOT), "how": HOW, "helpers": helpers}
